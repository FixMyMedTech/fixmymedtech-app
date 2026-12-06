from typing import Optional
import json

from fasthtml.common import *
from starlette.responses import RedirectResponse
import httpx

import features.auth.helper as auth_helper
import features.groups.api as groups_api
from components import page_shell, page_head, _js_json, lucide
from components import alert as alert_box
from i18n import t as make_t
from posthog_client import posthog_client

rt = APIRouter()

ORG_TYPES = ("hospital", "clinic", "health_centre", "lab", "engineering")

EDIT_ORG_JS = """
function toggleOrgCard(id) {
  var display = document.getElementById(id + '-display');
  var edit = document.getElementById(id + '-edit');
  var editing = edit.style.display !== 'none';
  display.style.display = editing ? '' : 'none';
  edit.style.display = editing ? 'none' : 'block';
  var btn = document.getElementById(id + '-btn');
  if (btn) btn.style.visibility = editing ? '' : 'hidden';
  if (!editing) { var first = edit.querySelector('input,select'); if (first) first.focus(); }
}
"""


def _card_head(title, card_id, _):
    return Div(H3(title, style="margin:0;"),
               Button(_("groups.edit"), type="button", cls="btn btn-secondary btn-sm",
                      onclick=f"toggleOrgCard('{card_id}')", id=f"{card_id}-btn"),
               cls="card-title",
               style="display:flex;justify-content:space-between;align-items:center;")


def _info(label, value, _):
    return Div(Dt(label), Dd(value or _("common.fallback")), cls="info-row")


def _field(label, control, for_):
    return Div(Label(label, cls="label", for_=for_), control, cls="form-group")


def _edit_actions(card_id, _):
    return Div(Button(_("groups.save"), type="submit", cls="btn btn-primary btn-sm"),
               Button(_("groups.cancel"), type="button", cls="btn btn-secondary btn-sm",
                      onclick=f"toggleOrgCard('{card_id}')"),
               style="display:flex;gap:8px;")


def _location_text(org: dict) -> str:
    lat, lng = org.get("latitude"), org.get("longitude")
    if lat is None or lng is None:
        return ""
    return f"{lat:.5f}, {lng:.5f}"


def _location_field(org: dict, _):
    """The organization's position, taken from the browser. A maintenance team
    with a location can be found nearby when someone registers a device."""
    lat, lng = org.get("latitude"), org.get("longitude")
    js = """
function orgUseLocation() {
    var status = document.getElementById('org-loc-status');
    if (!navigator.geolocation) { status.textContent = @@NO_GEO@@; return; }
    navigator.geolocation.getCurrentPosition(function (p) {
        var lat = p.coords.latitude.toFixed(6), lng = p.coords.longitude.toFixed(6);
        document.getElementById('org-lat').value = lat;
        document.getElementById('org-lng').value = lng;
        status.textContent = lat + ', ' + lng;
    }, function () { status.textContent = @@NO_GEO@@; }, { timeout: 15000 });
}
""".replace("@@NO_GEO@@", _js_json(_("maint_search.no_geo")))
    return Div(
        Label(_("groups.location_label"), cls="label"),
        Input(type="hidden", id="org-lat", name="latitude", value="" if lat is None else lat),
        Input(type="hidden", id="org-lng", name="longitude", value="" if lng is None else lng),
        Div(Button(lucide("map-pin"), " ", _("groups.location_use_mine"), type="button",
                   cls="btn btn-secondary btn-sm", onclick="orgUseLocation()"),
            Span(_location_text(org) or _("groups.location_none"), id="org-loc-status",
                 style="font-size:0.85rem;color:var(--c-text-3);"),
            style="display:flex;gap:10px;align-items:center;flex-wrap:wrap;"),
        P(_("groups.location_hint"), style="font-size:0.8rem;color:var(--c-text-3);margin:6px 0 0;"),
        Script(js),
        cls="form-group",
    )


def _basic_card(org: dict, _):
    card_id = "basic-info"
    org_type = org.get("type") or "hospital"
    display = Dl(
        _info(_("groups.name"), org.get("name", ""), _),
        _info(_("groups.type"), _(f"groups.type_{org_type}"), _),
        _info(_("groups.country"), org.get("country", ""), _),
        _info(_("groups.region"), org.get("region", ""), _),
        _info(_("groups.location_label"), _location_text(org), _),
        cls="info-list", style="padding:0;", id=f"{card_id}-display",
    )
    edit = Form(
        _field(_("groups.name"), Input(id="org-name", name="name", required=True, cls="input",
                                       value=org.get("name", "")), "org-name"),
        _field(_("groups.type"), Select(
            *[Option(_(f"groups.type_{value}"), value=value, selected=(org_type == value))
              for value in ORG_TYPES], id="org-type", name="type", cls="input"), "org-type"),
        Div(_field(_("groups.country"), Input(id="org-country", name="country", cls="input",
                                              value=org.get("country", "") or ""), "org-country"),
            _field(_("groups.region"), Input(id="org-region", name="region", cls="input",
                                             value=org.get("region", "") or ""), "org-region"),
            cls="form-row"),
        _location_field(org, _),
        _edit_actions(card_id, _),
        method="post", action=f"/groups/{org['id']}/edit",
        id=f"{card_id}-edit", style="display:none;",
    )
    return Div(_card_head(_("groups.basic_info"), card_id, _), display, edit, cls="card")


def _contact_card(org: dict, _):
    card_id = "contact-info"
    email = org.get("contact_email", "") or ""
    display = Dl(
        _info(_("groups.address"), org.get("address", ""), _),
        _info(_("groups.contact_email"),
              A(email, href=f"mailto:{email}") if email else "", _),
        cls="info-list", style="padding:0;", id=f"{card_id}-display",
    )
    edit = Form(
        _field(_("groups.address"), Input(id="org-address", name="address", cls="input",
                                          value=org.get("address", "") or "",
                                          placeholder=_("groups.address_placeholder")), "org-address"),
        _field(_("groups.contact_email"), Input(id="org-email", name="contact_email", type="email",
                                                cls="input", value=email), "org-email"),
        _edit_actions(card_id, _),
        method="post", action=f"/groups/{org['id']}/edit",
        id=f"{card_id}-edit", style="display:none;",
    )
    return Div(_card_head(_("groups.contact"), card_id, _), display, edit, cls="card")


def _member_manage_js(_):
    strings = {"searching": _("groups.profiles_searching"), "none": _("groups.search_no_results"),
               "add": _("groups.add"), "error": _("groups.search_error")}
    return "const AM_T = " + _js_json(strings) + ";" + """
function amEsc(v) {
  return String(v == null ? '' : v).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
}

let amDebounce = null;
function amOnInput(orgId) {
  clearTimeout(amDebounce);
  amDebounce = setTimeout(() => searchOrgProfiles(orgId), 250);
}

async function searchOrgProfiles(orgId) {
  const q = document.getElementById('am-search').value;
  const list = document.getElementById('am-results');
  const msg = document.getElementById('am-msg');
  list.innerHTML = '';
  msg.style.display = 'none';
  if (!q.trim()) return;
  msg.textContent = AM_T.searching;
  msg.style.display = 'block';
  try {
    const res = await fetch('/groups/' + orgId + '/search?q=' + encodeURIComponent(q), {headers:{'Accept':'application/json'}});
    const data = await res.json();
    msg.style.display = 'none';
    if (data.error) { msg.textContent = data.error; msg.style.display = 'block'; return; }
    if (!data.length) {
      list.innerHTML = '<div style="text-align:center;padding:16px;color:var(--c-text-3);">' + amEsc(AM_T.none) + '</div>';
      return;
    }
    const rows = data.map((p) => {
      const name = amEsc(p.full_name || p.username || '');
      const username = amEsc(p.username || p.email || '');
      return '<div class="card" style="display:flex;align-items:center;gap:12px;padding:10px 12px;margin-bottom:8px;">' +
        '<div style="font-size:0.875rem;flex:1;min-width:0;">' + name +
        (username ? ' <span style="color:var(--c-text-3);">(' + username + ')</span>' : '') + '</div>' +
        '<a class="btn btn-primary btn-sm" href="/groups/' + encodeURIComponent(orgId) + '/members/' + encodeURIComponent(p.id) + '/add">' + amEsc(AM_T.add) + '</a>' +
        '</div>';
    }).join('');
    list.innerHTML = rows;
  } catch (e) {
    msg.textContent = AM_T.error;
    msg.style.display = 'block';
  }
}
"""


def _add_member_dialog(org, _, org_id):
    return Dialog(
        Div(
            H3(_("groups.add_member_title"), style="margin:0 0 4px 0;font-size:1.05rem;"),
            P(_("groups.add_member_desc"),
              style="color:var(--c-text-3);font-size:0.8rem;margin:0 0 12px 0;"),
            Div(
                Input(id="am-search", name="q", cls="input",
                      placeholder=_("groups.search_placeholder"), style="flex:1;",
                      oninput=f"amOnInput('{org_id}')"),
                Button(_("groups.search"), type="button", cls="btn btn-primary",
                       onclick=f"searchOrgProfiles('{org_id}')"),
                style="display:flex;gap:8px;",
            ),
            Span(_("groups.search_no_results"), id="am-msg", style="display:none;color:var(--c-text-3);font-size:0.85rem;margin-top:8px;"),
            Div(id="am-results", style="margin-top:12px;"),
            Div(
                Button(_("groups.close"), type="button", cls="btn btn-secondary btn-sm",
                       onclick="document.getElementById('amDialog').close()"),
                style="text-align:right;margin-top:12px;",
            ),
            style="padding:18px;max-width:480px;width:90%;",
        ),
        id="amDialog",
        style="border:none;border-radius:12px;box-shadow:0 10px 40px rgba(0,0,0,.2);",
    )


def _invite_member_dialog(_, org_id):
    return Dialog(
        Div(
            H3(_("groups.invite_user_title"), style="margin:0 0 4px 0;font-size:1.05rem;"),
            P(_("groups.invite_user_desc"),
              style="color:var(--c-text-3);font-size:0.8rem;margin:0 0 14px 0;"),
            Form(
                Div(
                    Label(_("groups.invite_email"), for_="invite-email", cls="label"),
                    Input(id="invite-email", name="email", type="email", required=True,
                          cls="input", placeholder=_("groups.invite_email_placeholder"),
                          style="width:100%;margin-top:4px;"),
                    style="margin-bottom:12px;",
                ),
                Div(
                    Label(_("groups.member_role"), for_="invite-role", cls="label"),
                    Select(
                        Option(_("role.admin"), value="admin"),
                        Option(_("signup.role_technician"), value="technician", selected=True),
                        Option(_("signup.role_clinical"), value="clinical_staff"),
                        Option(_("role.engineering_staff"), value="engineering_staff"),
                        id="invite-role", name="role", cls="input", style="width:100%;margin-top:4px;",
                    ),
                    style="margin-bottom:14px;",
                ),
                Div(
                    Button(_("groups.invite_send"), type="submit", cls="btn btn-primary btn-sm"),
                    Button(_("groups.close"), type="button", cls="btn btn-secondary btn-sm",
                           onclick="document.getElementById('imDialog').close()"),
                    style="display:flex;justify-content:flex-end;gap:8px;",
                ),
                method="post", action=f"/groups/{org_id}/invite",
            ),
            style="padding:18px;max-width:480px;width:90%;",
        ),
        id="imDialog",
        style="border:none;border-radius:12px;box-shadow:0 10px 40px rgba(0,0,0,.2);",
    )


async def _get_member_organization(req, token, org_id):
    try:
        orgs = await groups_api.get_my_organizations(token)
    except httpx.HTTPStatusError as e:
        if e.response.status_code == 401:
            auth_helper.clear_session(req)
            return None, RedirectResponse("/login?expired=1", status_code=302)
        orgs = []
    except Exception:
        orgs = []
    return next((o for o in orgs if str(o.get("id")) == str(org_id)), None), None


ROLE_VALUES = ("admin", "technician", "clinical_staff", "engineering_staff")


def _role_label(_, role: str) -> str:
    return {
        "admin": _("role.admin"),
        "technician": _("signup.role_technician"),
        "clinical_staff": _("signup.role_clinical"),
        "engineering_staff": _("role.engineering_staff"),
    }.get(role, role)


def _role_select(_, selected: str, onchange: str = "",
                 style: str = "max-width:180px;padding:5px 8px;"):
    return Select(
        *(Option(_role_label(_, v), value=v, selected=v == selected) for v in ROLE_VALUES),
        name="role", cls="input", style=style,
        **({"onchange": onchange} if onchange else {}),
    )


@rt("/groups/{org_id}")
async def get_organization(req, org_id: str):
    token, redirect = auth_helper.require_auth(req)
    if redirect:
        return redirect
    lang = req.session.get("lang", "en")
    _ = make_t(lang)
    org, redirect = await _get_member_organization(req, token, org_id)
    if redirect:
        return redirect
    if not org or org.get("role") != "admin":
        return RedirectResponse("/groups", status_code=302)

    try:
        members = await groups_api.get_organization_members(token, org_id)
    except Exception:
        members = []
    member_rows = [
        Tr(
            Td(member.get("name", ""), style="font-size:0.875rem;"),
            Td(member.get("username") or member.get("email", ""), style="font-size:0.875rem;"),
            Td(Form(
                _role_select(_, member.get("role", ""), onchange="this.form.submit()"),
                method="post",
                action=f"/groups/{org_id}/members/{member['id']}/role",
            )),
            Td(Form(
                Button(_("groups.kick_out"), type="submit", cls="btn btn-danger btn-sm"),
                method="post",
                action=f"/groups/{org_id}/members/{member['id']}/remove",
                onsubmit=f"return confirm({_js_json(_('groups.confirm_remove_member'))});",
            )),
        )
        for member in members
    ]
    members_table = Table(
        Thead(Tr(
            Th(_("groups.member_name")),
            Th(_("groups.member_username")),
            Th(_("groups.member_role")),
            Th(_("groups.member_action")),
        )),
        Tbody(*member_rows) if member_rows else Tbody(
            Tr(Td(_("groups.no_members"), colspan="4",
                  style="text-align:center;padding:20px;color:var(--c-text-3);"))
        ),
    )

    try:
        join_requests = await groups_api.get_join_requests(token, org_id)
    except Exception:
        join_requests = []

    request_rows = [
        Tr(
            Td(req.get("name", ""), style="font-size:0.875rem;"),
            Td(req.get("username") or req.get("email", ""), style="font-size:0.875rem;"),
            Td(_role_label(_, req.get("role", "")), style="font-size:0.875rem;"),
            Td(
                Form(
                    _role_select(_, req.get("role", ""), style="max-width:150px;padding:4px 6px;"),
                    Button(_("groups.approve_btn"), type="submit", cls="btn btn-primary btn-sm"),
                    method="post",
                    action=f"/groups/{org_id}/join-requests/{req['id']}/approve",
                    style="display:flex;gap:6px;align-items:center;",
                ),
                Form(
                    Button(_("groups.reject_btn"), type="submit", cls="btn btn-secondary btn-sm"),
                    method="post",
                    action=f"/groups/{org_id}/join-requests/{req['id']}/reject",
                ),
                style="display:flex;gap:8px;justify-content:flex-end;",
            ),
        )
        for req in join_requests
    ]

    requests_table = Table(
        Thead(Tr(
            Th(_("groups.member_name")),
            Th(_("groups.member_username")),
            Th(_("groups.requested_role")),
            Th(_("groups.member_action"), style="text-align:right;"),
        )),
        Tbody(*request_rows),
    )

    pending_section = (
        Div(
            Div(
                H3(_("groups.pending_requests"), style="margin:0;"),
                Span(str(len(join_requests)), cls="badge badge-warn",
                     style="margin-left:8px;"),
                style="display:flex;align-items:center;margin-bottom:12px;",
            ),
            P(_("groups.pending_requests_desc"),
              style="color:var(--c-text-3);font-size:0.8rem;margin:0 0 12px 0;"),
            Div(requests_table, cls="table-wrap"),
            cls="card",
            style="max-width:960px;margin-top:16px;border-left:3px solid var(--warn);",
        )
        if join_requests else ""
    )

    content = Div(
        Script(EDIT_ORG_JS),
        Script(_member_manage_js(_)),
        alert_box(_("groups.invite_sent"), "success") if req.query_params.get("invited") else
        alert_box(_("groups.invite_email_required"), "error") if req.query_params.get("invite_error") else "",
        A(_("groups.back_to_groups"), href="/groups",
          style="font-size:0.875rem;color:var(--c-text-3);text-decoration:none;display:inline-block;margin-bottom:16px;"),
        page_head(org.get("name", ""),
                  Div(Span(_(f"groups.type_{org.get('type') or 'hospital'}"), cls="badge badge-neutral"),
                      Span(_("groups.manage_desc")),
                      style="display:flex;gap:10px;align-items:center;flex-wrap:wrap;color:var(--c-text-3);"),
                  "groups"),
        Div(_basic_card(org, _), _contact_card(org, _),
            cls="two-col", style="max-width:960px;"),
        pending_section,
        Div(
            Div(
                H3(_("groups.members"), style="margin:0;"),
                Div(
                    Button(_("groups.invite_user_btn"), type="button", cls="btn btn-primary btn-sm",
                           onclick="document.getElementById('imDialog').showModal()"),
                    Button(_("groups.add_user_btn"), type="button", cls="btn btn-secondary btn-sm",
                           onclick="document.getElementById('amDialog').showModal()"),
                    style="display:flex;gap:8px;",
                ),
                style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px;",
            ),
            Div(members_table, cls="table-wrap"),
            cls="card", style="max-width:960px;margin-top:16px;",
        ),
        _add_member_dialog(org, _, org_id),
        _invite_member_dialog(_, org_id),
    )
    return page_shell(content, current="/groups", title=org.get("name", ""), lang=lang)


@rt("/groups/{org_id}/edit")
async def post(req, org_id: str, name: Optional[str] = None, type: Optional[str] = None,
               country: Optional[str] = None, region: Optional[str] = None,
               address: Optional[str] = None, contact_email: Optional[str] = None,
               latitude: Optional[str] = None, longitude: Optional[str] = None):
    token, redirect = auth_helper.require_auth(req)
    if redirect:
        return redirect
    data = {}
    try:
        if (latitude or "").strip() and (longitude or "").strip():
            data["latitude"] = float(latitude)
            data["longitude"] = float(longitude)
    except ValueError:
        pass
    if name is not None:
        data["name"] = name.strip()
    if type in ORG_TYPES:
        data["type"] = type
    if country is not None:
        data["country"] = country.strip()
    if region is not None:
        data["region"] = region.strip()
    if address is not None:
        data["address"] = address.strip()
    if contact_email is not None:
        data["contact_email"] = contact_email.strip()
    try:
        await groups_api.update_organization(token, org_id, data)
        if posthog_client is not None:
            posthog_client.capture(
                event="organization_updated",
                properties={"updated_field_count": len(data), "organization_type": data.get("type", "")},
            )
    except Exception:
        pass
    return RedirectResponse(f"/groups/{org_id}", status_code=303)


@rt("/groups/{org_id}/members/{member_id}/remove")
async def remove_member(req, org_id: str, member_id: str):
    token, redirect = auth_helper.require_auth(req)
    if redirect:
        return redirect
    try:
        await groups_api.remove_organization_member(token, org_id, member_id)
        if posthog_client is not None:
            posthog_client.capture(event="organization_member_removed")
    except Exception:
        pass
    return RedirectResponse(f"/groups/{org_id}", status_code=303)


@rt("/groups/{org_id}/members/{member_id}/role")
async def update_member_role(req, org_id: str, member_id: str, role: str = ""):
    token, redirect = auth_helper.require_auth(req)
    if redirect:
        return redirect
    if role in ("admin", "technician", "clinical_staff", "engineering_staff"):
        try:
            await groups_api.update_organization_member(token, org_id, member_id, role)
        except Exception:
            pass
    return RedirectResponse(f"/groups/{org_id}", status_code=303)


@rt("/groups/{org_id}/join-requests/{request_id}/approve")
async def approve_join_request(req, org_id: str, request_id: str, role: str = ""):
    token, redirect = auth_helper.require_auth(req)
    if redirect:
        return redirect
    if role in ROLE_VALUES:
        try:
            await groups_api.approve_join_request(token, org_id, request_id, role)
            if posthog_client is not None:
                posthog_client.capture(
                    event="join_request_approved",
                    properties={"member_role": role},
                )
        except Exception:
            pass
    return RedirectResponse(f"/groups/{org_id}", status_code=303)


@rt("/groups/{org_id}/join-requests/{request_id}/reject")
async def reject_join_request(req, org_id: str, request_id: str):
    token, redirect = auth_helper.require_auth(req)
    if redirect:
        return redirect
    try:
        await groups_api.reject_join_request(token, org_id, request_id)
    except Exception:
        pass
    return RedirectResponse(f"/groups/{org_id}", status_code=303)


@rt("/groups/{org_id}/leave")
async def leave_group(req, org_id: str):
    token, redirect = auth_helper.require_auth(req)
    if redirect:
        return redirect
    try:
        await groups_api.leave_organization(token, org_id)
    except Exception:
        pass
    return RedirectResponse("/groups", status_code=303)


@rt("/groups/{org_id}/delete")
async def delete_group(req, org_id: str):
    token, redirect = auth_helper.require_auth(req)
    if redirect:
        return redirect
    lang = req.session.get("lang", "en")
    _ = make_t(lang)
    try:
        await groups_api.delete_organization(token, org_id)
    except httpx.HTTPStatusError as e:
        if e.response.status_code == 400:
            return page_shell(
                Script(f"alert({json.dumps(_('groups.delete_has_devices'))}); window.location='/groups';"),
                current="/groups", lang=lang,
            )
    except Exception:
        pass
    return RedirectResponse("/groups", status_code=303)


@rt("/groups/{org_id}/search")
async def search_org_profiles(req, org_id: str):
    token, redirect = auth_helper.require_auth(req)
    if redirect:
        return redirect
    q = req.query_params.get("q", "")
    try:
        profiles = await groups_api.search_profiles(token, org_id, q)
    except Exception:
        profiles = []
    return JSONResponse([p for p in profiles if p.get("id")])


@rt("/groups/{org_id}/members/{profile_id}/add")
async def add_member(req, org_id: str, profile_id: str):
    token, redirect = auth_helper.require_auth(req)
    if redirect:
        return redirect
    try:
        await groups_api.add_organization_member(
            token, org_id, {"profile_id": profile_id, "role": "technician"},
        )
    except Exception:
        pass
    return RedirectResponse(f"/groups/{org_id}", status_code=303)


@rt("/groups/{org_id}/invite")
async def invite_member(req, org_id: str, email: str = "", role: str = "technician"):
    token, redirect = auth_helper.require_auth(req)
    if redirect:
        return redirect
    lang = req.session.get("lang", "en")
    _ = make_t(lang)
    if not email.strip():
        return RedirectResponse(f"/groups/{org_id}?invite_error=1", status_code=303)
    try:
        await groups_api.invite_organization_member(
            token, org_id, {"email": email.strip(), "role": role},
        )
    except httpx.HTTPStatusError as e:
        detail = ""
        try:
            detail = e.response.json().get("detail", "")
        except Exception:
            detail = ""
        return page_shell(
            Script(f"alert({json.dumps(detail or _('groups.invite_failed'))});"
                   f" window.location={json.dumps(f'/groups/{org_id}')};"),
            current="/groups", lang=lang,
        )
    except Exception:
        return page_shell(
            Script(f"alert({json.dumps(_('groups.invite_failed'))});"
                   f" window.location={json.dumps(f'/groups/{org_id}')};"),
            current="/groups", lang=lang,
        )
    return RedirectResponse(f"/groups/{org_id}?invited=1", status_code=303)
