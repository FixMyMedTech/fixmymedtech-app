from fasthtml.common import *
from starlette.responses import RedirectResponse
from urllib.parse import quote
import httpx
import features.groups.api as groups_api
import features.auth.helper as auth_helper
from i18n import t as make_t
from components import page_shell, status_badge, lucide

rt = APIRouter()

GEOLOC_JS = """
function hsMessage(key){
  var m = document.getElementById('hs-geo-msg');
  var l = document.getElementById('hs-loading');
  if (l) l.style.display = 'none';
  if (!m) return;
  m.textContent = key ? (m.dataset[key] || '') : '';
  m.style.display = key ? '' : 'none';
}
function hsSubmit(){
  // A pending automatic re-search (distance changed) would submit twice.
  if (typeof hsSearchTimer !== 'undefined') clearTimeout(hsSearchTimer);
  var form = document.getElementById('hs-search-form');
  if (!form) return;
  if (form.requestSubmit) form.requestSubmit(); else form.submit();
}
// "Near me": the browser's position, then search within the chosen distance.
// A typed name narrows the nearby results.
function fillLocation(){
  if (!navigator.geolocation) { hsMessage('nogeo'); return; }
  hsMessage('');
  var l = document.getElementById('hs-loading');
  if (l) l.style.display = 'flex';
  navigator.geolocation.getCurrentPosition(function(p){
    document.getElementById('hs-lat').value = p.coords.latitude.toFixed(6);
    document.getElementById('hs-lng').value = p.coords.longitude.toFixed(6);
    hsSubmit();
  }, function(){ hsMessage('nogeo'); }, {timeout: 15000});
}
// "Search": by name only, so a previous location does not narrow it.
function hsSearchByName(){
  var q = document.getElementById('hs-q');
  if (!q || q.value.trim().length < 2) { hsMessage('needname'); if (q) q.focus(); return; }
  hsMessage('');
  document.getElementById('hs-lat').value = '';
  document.getElementById('hs-lng').value = '';
  hsSubmit();
}
document.addEventListener('keydown', function(e){
  if (e.key === 'Enter' && e.target && e.target.id === 'hs-q') {
    e.preventDefault(); hsSearchByName();
  }
});
function pickHS(el){
  document.getElementById('hs-osm-id').value = el.dataset.osmId || '';
  document.getElementById('hs-osm-type').value = el.dataset.osmType || '';
  document.getElementById('hs-name').value = el.dataset.name || '';
  document.getElementById('hs-country').value = el.dataset.country || '';
  document.getElementById('hs-region').value = el.dataset.region || '';
  document.getElementById('hs-address').value = el.dataset.address || '';
  document.getElementById('hs-fac-lat').value = el.dataset.lat || '';
  document.getElementById('hs-fac-lng').value = el.dataset.lng || '';
  document.getElementById('hs-existing-org-id').value = el.dataset.existingOrgId || '';
  document.getElementById('hs-submit').disabled = false;
  // Inviting an administrator is offered (optional, encouraged) when the
  // facility would otherwise have none: a new import, or a registered
  // facility without an administrator (nobody can approve join requests).
  var wrap = document.getElementById('hs-admin-wrap');
  if (wrap) {
    var offerInvite = !el.dataset.existingOrgId || el.dataset.hasAdmin !== '1';
    wrap.style.display = offerInvite ? '' : 'none';
    var em = document.getElementById('hs-admin-email');
    if (em && !offerInvite) em.value = '';
  }
}
function toggleNewFacility(show){
  var box = document.getElementById('hs-create');
  if (!box) return;
  var open = (show === undefined) ? (box.style.display === 'none') : show;
  box.style.display = open ? '' : 'none';
  if (open) {
    var n = document.getElementById('hs-new-name');
    var q = document.getElementById('hs-q');
    if (n && q && !n.value.trim()) n.value = q.value.trim();
    if (n) n.focus();
    box.scrollIntoView({block: 'nearest'});
    captureNewFacilityLocation();
  }
}
// GPS for a new facility: the search location if one was set, otherwise
// the browser's current position (the user is usually at the facility).
function captureNewFacilityLocation(force){
  var lat = document.getElementById('hs-new-lat');
  var lng = document.getElementById('hs-new-lng');
  var status = document.getElementById('hs-new-loc');
  if (!lat || !lng) return;
  function show(){
    if (!status) return;
    status.textContent = (lat.value && lng.value)
      ? status.dataset.ok.replace('{coords}', (+lat.value).toFixed(5) + ', ' + (+lng.value).toFixed(5))
      : status.dataset.none;
  }
  if (!force && lat.value && lng.value) { show(); return; }
  var sLat = document.getElementById('hs-lat'), sLng = document.getElementById('hs-lng');
  if (!force && sLat && sLng && sLat.value.trim() && sLng.value.trim()) {
    lat.value = sLat.value.trim(); lng.value = sLng.value.trim(); show(); return;
  }
  if (!navigator.geolocation) { show(); return; }
  if (status) status.textContent = status.dataset.wait;
  navigator.geolocation.getCurrentPosition(function(p){
    lat.value = p.coords.latitude.toFixed(6);
    lng.value = p.coords.longitude.toFixed(6);
    show();
  }, function(){ show(); }, {enableHighAccuracy: true, timeout: 15000});
}
// The creator cannot be admin when inviting an administrator: switch the
// role away from admin and disable that option while an email is typed.
function syncCreatorRole(){
  var em = document.getElementById('hs-new-admin-email');
  var sel = document.getElementById('hs-new-role');
  if (!em || !sel) return;
  var inviting = em.value.trim() !== '';
  var adminOpt = sel.querySelector('option[value="admin"]');
  if (adminOpt) adminOpt.disabled = inviting;
  if (inviting && sel.value === 'admin') sel.value = 'technician';
  if (!inviting && sel.dataset.touched !== '1') sel.value = 'admin';
  var note = document.getElementById('hs-new-role-note');
  if (note) note.style.display = inviting ? '' : 'none';
}
document.addEventListener('submit', function(e){
  var f = e.target;
  if (f && f.id === 'hs-search-form') {
    var l = document.getElementById('hs-loading');
    var b = document.getElementById('hs-scan-btn');
    if (l) l.style.display = 'flex';
    if (b) b.disabled = true;
  }
});
var hsSearchTimer = null;
function scheduleHealthsiteSearch(){
  clearTimeout(hsSearchTimer);
  var lat = document.getElementById('hs-lat');
  var lng = document.getElementById('hs-lng');
  var form = document.getElementById('hs-search-form');
  if (!lat || !lng || !form || !lat.value.trim() || !lng.value.trim()) return;
  hsSearchTimer = setTimeout(function(){
    if (form.requestSubmit) form.requestSubmit();
    else form.submit();
  }, 700);
}
document.addEventListener('change', function(e){
  if (e.target && e.target.id === 'hs-radius') scheduleHealthsiteSearch();
});
"""


def _flash(req):
    flash = req.query_params.get("flash", "")
    ok = req.query_params.get("ok", "")
    if not flash:
        return ""
    color = "var(--c-green)" if ok == "1" else "var(--c-danger)"
    return Div(flash, style=f"color:{color};font-size:0.875rem;margin-bottom:14px;")


def _source_badge(source: str, _):
    if source == "healthsites.io":
        return Span(_("groups.source_imported"), cls="badge badge-blue")
    return Span(_("groups.source_app"), cls="badge badge-green")


def _loc_str(org: dict) -> str:
    bits = []
    if org.get("region"):
        bits.append(str(org["region"]))
    if org.get("address"):
        bits.append(str(org["address"]))
    return (" · " + " · ".join(bits)) if bits else ""


def _organization_action_dialog(org_id: str, action: str, _, *, destructive=False, has_devices=False):
    is_leave = action == "leave"
    blocked = action == "delete" and has_devices
    dialog_id = f"{action}-org-{org_id}"
    return Dialog(
        Div(
            H3(_("groups.leave_title" if is_leave else "groups.delete_blocked_title" if blocked else "groups.delete_title"),
               style="margin:0 0 4px 0;font-size:1.05rem;"),
            P(_("groups.leave_message" if is_leave else "groups.delete_blocked_message" if blocked else "groups.delete_message"),
              style="color:var(--c-text-3);font-size:0.8rem;margin:0 0 14px 0;"),
            Form(
                Button(_("groups.cancel"), type="button", cls="btn btn-secondary btn-sm",
                       onclick=f"document.getElementById('{dialog_id}').close()"),
                Button(_("groups.accept"), type="submit",
                       cls="btn btn-danger btn-sm" if destructive else "btn btn-warning btn-sm"),
                method="post", action=f"/groups/{org_id}/{action}",
                style="display:flex;justify-content:flex-end;gap:8px;",
            ) if not blocked else
            Div(
                Button(_("groups.cancel"), type="button", cls="btn btn-secondary btn-sm",
                       onclick=f"document.getElementById('{dialog_id}').close()"),
                style="display:flex;justify-content:flex-end;",
            ),
            style="padding:18px;max-width:420px;",
        ),
        id=dialog_id,
        style="border:none;border-radius:12px;box-shadow:0 10px 40px rgba(0,0,0,.2);",
    )


def _org_card(org: dict, _):
    is_admin = org.get("role") == "admin"
    loc = _loc_str(org)
    card_actions = Div(
        A(_("groups.view"), href=f"/groups/{org['id']}/view",
          cls="btn btn-secondary btn-sm"),
        A(_("groups.manage"), href=f"/groups/{org['id']}",
          cls="btn btn-primary btn-sm") if is_admin else "",
        Button(_("groups.leave"), type="button", cls="btn btn-warning btn-sm",
               onclick=f"document.getElementById('leave-org-{org['id']}').showModal()"),
        Button(_("groups.delete"), type="button", cls="btn btn-danger btn-sm",
               onclick=f"document.getElementById('delete-org-{org['id']}').showModal()") if is_admin else "",
        style="display:flex;gap:8px;margin-top:12px;",
    )

    return Div(
        Div(
            Div(
                H3(org.get("name", ""), style="margin:0 0 4px 0;font-size:1.1rem;"),
                P(f"{_('groups.country')}: {org.get('country', '') or '—'} {loc}",
                  style="color:var(--c-text-3);font-size:0.85rem;margin:0;"),
                style="flex:1;min-width:0;",
            ),
            Div(
                status_badge(org.get("role") or "member", "fault") if org.get("role") else "",
                _source_badge(org.get("source", "app"), _),
                style="flex-shrink:0;margin-left:12px;display:flex;flex-direction:column;gap:4px;align-items:flex-end;",
            ),
            style="display:flex;flex-wrap:wrap;align-items:flex-start;gap:12px;",
        ),
        card_actions,
        _organization_action_dialog(org["id"], "leave", _),
        _organization_action_dialog(org["id"], "delete", _, destructive=True,
                                    has_devices=org.get("has_devices", False)) if is_admin else "",
        cls="card",
    )


def _cancel_request_dialog(req: dict, _):
    dialog_id = f"cancel-req-{req['id']}"
    return Dialog(
        Div(
            H3(_("groups.cancel_request_title"),
               style="margin:0 0 4px 0;font-size:1.05rem;"),
            P(_("groups.cancel_request_message").format(name=req.get("organization_name", "")),
              style="color:var(--c-text-3);font-size:0.8rem;margin:0 0 14px 0;"),
            Form(
                Button(_("groups.cancel"), type="button", cls="btn btn-secondary btn-sm",
                       onclick=f"document.getElementById('{dialog_id}').close()"),
                Button(_("groups.cancel_request"), type="submit", cls="btn btn-warning btn-sm"),
                method="post", action=f"/groups/cancel-request/{req['id']}",
                style="display:flex;justify-content:flex-end;gap:8px;",
            ),
            style="padding:18px;max-width:420px;",
        ),
        id=dialog_id,
        style="border:none;border-radius:12px;box-shadow:0 10px 40px rgba(0,0,0,.2);",
    )


def _pending_request_card(req: dict, _):
    created = (req.get("created_at") or "")[:10]
    details = [_("groups.requested_role")]
    details.append({
        "admin": _("role.admin"),
        "technician": _("signup.role_technician"),
        "clinical_staff": _("signup.role_clinical"),
        "engineering_staff": _("role.engineering_staff"),
    }.get(req.get("role", ""), req.get("role", "")))
    if created:
        details.append(created)

    org_id = req.get("organization_id", "")
    return Div(
        Div(
            Div(
                H3(req.get("organization_name", ""), style="margin:0 0 4px 0;font-size:1.1rem;"),
                P(" · ".join(details), style="color:var(--c-text-3);font-size:0.85rem;margin:0;"),
                style="flex:1;min-width:0;",
            ),
            Div(
                Span(_("groups.requested_access"), cls="badge badge-amber",
                     style="flex-shrink:0;"),
                _source_badge(req.get("source", "app"), _),
                style="flex-shrink:0;margin-left:12px;display:flex;flex-direction:column;gap:4px;align-items:flex-end;",
            ),
            style="display:flex;flex-wrap:wrap;align-items:flex-start;gap:12px;",
        ),
        P(_("groups.requested_access_desc"),
          style="color:var(--c-text-3);font-size:0.8rem;margin:12px 0 0 0;"),
        Div(
            A(_("groups.view"), href=f"/groups/{org_id}/view", cls="btn btn-secondary btn-sm"),
            Button(_("groups.cancel_request"), type="button", cls="btn btn-warning btn-sm",
                   onclick=f"document.getElementById('cancel-req-{req['id']}').showModal()"),
            style="display:flex;gap:8px;margin-top:12px;",
        ),
        _cancel_request_dialog(req, _),
        cls="card",
        style="border-left:3px solid var(--c-amber);",
    )


def _pending_request_cards(requests, _):
    """Cards for organizations the user has requested but not yet joined.
    Rendered at the bottom of the organization list."""
    return [_pending_request_card(r, _) for r in requests]


ROLE_LABEL_KEYS = {
    "admin": "role.admin",
    "technician": "signup.role_technician",
    "clinical_staff": "signup.role_clinical",
    "engineering_staff": "role.engineering_staff",
}


async def _my_invitations(token: str) -> list:
    try:
        return await groups_api.get_my_invitations(token)
    except Exception:
        return []


def _invitation_card(inv: dict, _):
    role = _(ROLE_LABEL_KEYS.get(inv.get("role", ""), inv.get("role", "")))
    who = inv.get("invited_by_name") or ""
    text = (_("groups.invitation_desc").format(inviter=who, role=role) if who
            else _("groups.invitation_desc_anon").format(role=role))
    inv_id = inv["id"]
    return Div(
        Div(
            Div(
                H3(inv.get("organization_name", ""), style="margin:0 0 4px 0;font-size:1.1rem;"),
                P(text, style="color:var(--c-text-3);font-size:0.85rem;margin:0;"),
                style="flex:1;min-width:0;",
            ),
            Span(_("groups.invitation_badge"), cls="badge badge-blue", style="flex-shrink:0;"),
            style="display:flex;flex-wrap:wrap;align-items:flex-start;gap:12px;",
        ),
        Div(
            Form(Button(_("groups.accept_btn"), type="submit", cls="btn btn-primary btn-sm"),
                 method="post", action=f"/groups/invitations/{inv_id}/accept"),
            Form(Button(_("groups.decline_btn"), type="submit", cls="btn btn-secondary btn-sm"),
                 method="post", action=f"/groups/invitations/{inv_id}/decline"),
            style="display:flex;gap:8px;margin-top:12px;",
        ),
        cls="card",
        style="border-left:3px solid var(--c-primary);",
    )


def _invitation_cards(invitations, _):
    if not invitations:
        return ""
    return Div(
        H2(_("groups.invitations_heading"), style="font-size:1rem;margin:0;"),
        *[_invitation_card(i, _) for i in invitations],
        style="display:flex;flex-direction:column;gap:12px;",
    )


def _org_dialog(_):
    return Dialog(
        Div(
            H3(_("groups.modal_org_title"), style="margin:0 0 4px 0;font-size:1.05rem;"),
            P(_("groups.modal_org_desc"),
              style="color:var(--c-text-3);font-size:0.8rem;margin:0 0 10px 0;"),
            Form(
                Div(
                    Div(
                        Div(Label(_("groups.name"), cls="label"),
                            Div(Input(name="name", cls="input", placeholder=_("groups.site_name_placeholder")),
                                style="display:flex;flex-direction:column;")),
                        Div(Label(_("groups.type"), cls="label"),
                            Div(Select(
                                    Option(_("groups.type_hospital"), value="hospital", selected=True),
                                    Option(_("groups.type_clinic"), value="clinic"),
                                    Option(_("groups.type_health_centre"), value="health_centre"),
                                    Option(_("groups.type_lab"), value="lab"),
                                    Option(_("groups.type_engineering"), value="engineering"),
                                    name="type", cls="input"),
                                style="display:flex;flex-direction:column;")),
                        cls="form-row",
                    ),
                    cls="form-group",
                ),
                Div(
                    Div(
                        Div(Label(_("groups.country"), cls="label"),
                            Div(Input(name="country", cls="input", placeholder="HN"),
                                style="display:flex;flex-direction:column;")),
                        Div(Label(_("groups.region"), cls="label"),
                            Div(Input(name="region", cls="input", placeholder=_("groups.region_placeholder")),
                                style="display:flex;flex-direction:column;")),
                        cls="form-row",
                    ),
                    cls="form-group",
                ),
                Div(
                    Div(Label(_("groups.address"), cls="label"),
                        Div(Input(name="address", cls="input", placeholder=_("groups.address_placeholder")),
                            style="display:flex;flex-direction:column;")),
                    cls="form-group",
                ),
                Div(
                    Div(Label(_("groups.contact_email"), cls="label"),
                        Div(Input(name="contact_email", type="email", cls="input"),
                            style="display:flex;flex-direction:column;")),
                    cls="form-group",
                ),
                Div(
                    Button(_("groups.org_create_btn"), type="submit", cls="btn btn-primary btn-sm"),
                    Button(_("groups.close_btn"), type="button", cls="btn btn-secondary btn-sm",
                           onclick="document.getElementById('orgDialog').close()"),
                    style="display:flex;gap:10px;margin-top:14px;",
                ),
                method="post",
                action="/groups/add-organization",
                cls="form-group"
            ),
            style="padding:18px;max-width:420px;",
        ),
        id="orgDialog",
        style="border:none;border-radius:12px;box-shadow:0 10px 40px rgba(0,0,0,.2);",
    )


def _fac_meta(fac: dict) -> str:
    bits = []
    if fac.get("country"):
        bits.append(str(fac["country"]))
    if fac.get("region"):
        bits.append(str(fac["region"]))
    if fac.get("address"):
        bits.append(str(fac["address"]))
    if fac.get("distance_km") is not None:
        bits.append(f"{fac['distance_km']:.1f} km")
    return " · ".join(bits)


def _hs_results(results, _, search, import_url="/groups/import-healthsite"):
    if not results:
        return P(_("groups.no_results"),
                 style="color:var(--c-text-3);font-size:0.85rem;margin:10px 0 0 0;")

    rows = []
    has_joinable = False
    for fac in results:
        # Name above its details, so both stay readable on a phone.
        text = Div(Span(fac.get("name", ""), cls="fmt-row-name"),
                   Div(_fac_meta(fac), cls="fmt-row-meta"),
                   style="display:flex;flex-direction:column;min-width:0;flex:1;")
        if fac.get("already_imported"):
            # Selectable: joining the existing org beats creating a duplicate.
            has_joinable = True
            rows.append(
                Label(
                    Input(type="radio", name="sel", onchange="pickHS(this)",
                          data_osm_id=fac.get("osm_id", ""), data_osm_type=fac.get("osm_type", ""),
                          data_name=fac.get("name", ""), data_country=fac.get("country", ""),
                          data_region=fac.get("region", ""), data_address=fac.get("address", ""),
                          data_lat=fac.get("lat") or "", data_lng=fac.get("lng") or "",
                          data_existing_org_id=fac.get("existing_org_id", ""),
                          data_has_admin="1" if fac.get("has_admin") else "0",
                          style="margin-right:10px;"),
                    text,
                    Span(_("groups.registered_badge") if fac.get("registered") else _("groups.already_imported"),
                         cls="badge badge-gray", style="margin-left:8px;flex-shrink:0;"),
                    style="display:flex;align-items:center;padding:var(--space-3) var(--space-4);border-radius:var(--radius-card);background:var(--c-green-lt,#eefaf3);margin-bottom:6px;cursor:pointer;",
                )
            )
            continue
        rows.append(
            Label(
                Input(type="radio", name="sel", onchange="pickHS(this)",
                      data_osm_id=fac.get("osm_id", ""), data_osm_type=fac.get("osm_type", ""),
                      data_name=fac.get("name", ""), data_country=fac.get("country", ""),
                      data_region=fac.get("region", ""), data_address=fac.get("address", ""),
                          data_lat=fac.get("lat") or "", data_lng=fac.get("lng") or "",
                      style="margin-right:10px;"),
                text,
                style="display:flex;align-items:center;padding:var(--space-3) var(--space-4);border-radius:var(--radius-card);background:var(--c-blue-lt,#eef3fc);margin-bottom:6px;cursor:pointer;",
            )
        )

    return Div(
        Div(*rows, style="margin-top:10px;max-height:min(45vh,360px);overflow-y:auto;padding-right:6px;"),
        (P(_("groups.join_existing_hint"),
            style="color:var(--c-text-3);font-size:0.78rem;margin:8px 0 0 0;")
         if has_joinable else None),
        Form(
            Input(type="hidden", name="osm_id", id="hs-osm-id"),
            Input(type="hidden", name="osm_type", id="hs-osm-type"),
            Input(type="hidden", name="name", id="hs-name"),
            Input(type="hidden", name="country", id="hs-country"),
            Input(type="hidden", name="region", id="hs-region"),
            Input(type="hidden", name="address", id="hs-address"),
            Input(type="hidden", name="lat", id="hs-fac-lat"),
            Input(type="hidden", name="lng", id="hs-fac-lng"),
            Input(type="hidden", name="existing_org_id", id="hs-existing-org-id"),
            Label(_("signup.role_label"), for_="hs-role", cls="label",
                  style="display:block;margin-top:10px;"),
            Select(
                Option(_("signup.role_technician"), value="technician", selected=True),
                Option(_("signup.role_clinical"), value="clinical_staff"),
                Option(_("role.engineering_staff"), value="engineering_staff"),
                name="role", id="hs-role", cls="input"
            ),
            # Shown (optional, encouraged) when the facility would otherwise
            # have no administrator: a new import, or a registered one without.
            Div(
                Label(_("groups.import_invite_label"), for_="hs-admin-email", cls="label",
                      style="display:block;margin-top:10px;"),
                P(_("groups.no_admin_reason"),
                  style="color:var(--c-text-3);font-size:0.78rem;margin:0 0 6px 0;"),
                Input(type="email", name="admin_email", id="hs-admin-email", cls="input",
                      placeholder="admin@example.org", autocomplete="off"),
                P(_("groups.invite_admin_help"),
                  style="color:var(--c-text-3);font-size:0.78rem;margin:4px 0 0 0;"),
                id="hs-admin-wrap",
            ),
            Button(_("groups.add_selected_btn"), type="submit", id="hs-submit", disabled=True,
                   cls="btn btn-primary btn-sm", style="margin-top:12px;"),
            method="post",
            action=import_url,
            style="margin-top:12px;",
        ),
    )


FACILITY_TYPE_KEYS = (
    ("hospital", "groups.type_hospital"),
    ("clinic", "groups.type_clinic"),
    ("health_centre", "groups.type_health_centre"),
    ("lab", "groups.type_lab"),
)


def _new_facility_form(_, create_url, values=None, confirm=False, open_=False):
    """The "my facility is not in the list" form: create a facility and,
    optionally, invite the person who will administer it."""
    v = values or {}
    inviting = bool((v.get("admin_email") or "").strip())
    role = v.get("creator_role") or ("technician" if inviting else "admin")
    if inviting and role == "admin":
        role = "technician"

    def field(label, *inner, for_=None):
        return Div(Label(label, cls="label", for_=for_),
                   Div(*inner, style="display:flex;flex-direction:column;"),
                   cls="form-group", style="margin-bottom:10px;")

    role_options = [
        Option(_("role.admin"), value="admin", selected=(role == "admin"), disabled=inviting),
        Option(_("signup.role_technician"), value="technician", selected=(role == "technician")),
        Option(_("signup.role_clinical"), value="clinical_staff", selected=(role == "clinical_staff")),
        Option(_("role.engineering_staff"), value="engineering_staff",
               selected=(role == "engineering_staff")),
    ]

    return Div(
        H4(_("groups.create_title"), style="margin:0 0 4px 0;font-size:0.95rem;"),
        P(_("groups.create_desc"), style="color:var(--c-text-3);font-size:0.8rem;margin:0 0 10px 0;"),
        Form(
            field(_("groups.name"),
                  Input(name="name", id="hs-new-name", cls="input", required=True,
                        value=v.get("name", ""), placeholder=_("groups.site_name_placeholder")),
                  for_="hs-new-name"),
            Div(
                field(_("groups.type"),
                      Select(*[Option(_(k), value=val, selected=(v.get("type", "clinic") == val))
                               for val, k in FACILITY_TYPE_KEYS],
                             name="type", id="hs-new-type", cls="input"),
                      for_="hs-new-type"),
                field(_("groups.country"),
                      Input(name="country", id="hs-new-country", cls="input",
                            value=v.get("country", "")),
                      for_="hs-new-country"),
                cls="form-row",
            ),
            field(_("groups.city_label"),
                  Input(name="address", id="hs-new-address", cls="input",
                        value=v.get("address", ""), placeholder=_("groups.address_placeholder")),
                  for_="hs-new-address"),
            Input(type="hidden", name="latitude", id="hs-new-lat", value=v.get("latitude", "")),
            Input(type="hidden", name="longitude", id="hs-new-lng", value=v.get("longitude", "")),
            Div(
                Span("", id="hs-new-loc", aria_live="polite",
                     data_ok=_("groups.location_captured"), data_none=_("groups.location_missing"),
                     data_wait=_("groups.location_waiting"),
                     style="color:var(--c-text-3);font-size:0.8rem;"),
                Button(_("groups.location_retry"), type="button", cls="btn btn-secondary btn-sm",
                       onclick="captureNewFacilityLocation(true)"),
                style="display:flex;align-items:center;gap:10px;flex-wrap:wrap;margin-bottom:10px;",
            ),
            Fieldset(
                Legend(_("groups.invite_admin_heading"),
                       style="font-size:0.85rem;font-weight:600;padding:0 4px;"),
                field(_("groups.admin_email_label"),
                      Input(type="email", name="admin_email", id="hs-new-admin-email", cls="input",
                            value=v.get("admin_email", ""), placeholder="admin@example.org",
                            autocomplete="off", oninput="syncCreatorRole()"),
                      for_="hs-new-admin-email"),
                P(_("groups.invite_admin_help"),
                  style="color:var(--c-text-3);font-size:0.78rem;margin:0 0 10px 0;"),
                field(_("groups.your_role_label"),
                      Select(*role_options, name="creator_role", id="hs-new-role", cls="input",
                             onchange="this.dataset.touched='1'"),
                      for_="hs-new-role"),
                P(_("groups.your_role_admin_note"), id="hs-new-role-note",
                  style="color:var(--c-text-3);font-size:0.78rem;margin:0;"
                        + ("" if inviting else "display:none;")),
                style="border:1px solid var(--c-border,#e5e7eb);border-radius:8px;padding:10px 12px;margin:4px 0 10px 0;",
            ),
            (Label(Input(type="checkbox", name="confirm_new", value="1", style="margin-right:8px;"),
                   _("groups.create_anyway"),
                   style="display:flex;align-items:center;font-size:0.85rem;margin-bottom:10px;")
             if confirm else None),
            Button(_("groups.create_facility_btn"), type="submit", cls="btn btn-primary btn-sm"),
            method="post",
            action=create_url,
        ),
        # Re-opened after an error: refresh the location line once the page's
        # scripts (GEOLOC_JS) have loaded.
        (Script("document.addEventListener('DOMContentLoaded', function(){"
                " if (window.captureNewFacilityLocation) captureNewFacilityLocation(); });")
         if open_ else None),
        id="hs-create",
        style="margin-top:14px;padding-top:12px;border-top:1px solid var(--c-border,#e5e7eb);"
              + ("" if open_ else "display:none;"),
    )


HS_RADIUS_CHOICES = ("1", "2", "10", "50")  # km; the backend accepts up to 50
HS_MAX_RADIUS_KM = 50.0


def _hs_dialog(_, results=None, search=None, error="",
               search_url="/groups/search-healthsites",
               import_url="/groups/import-healthsite",
               create_url="/groups/create-healthsite",
               dialog_id="hsDialog", query="",
               create_open=False, create_values=None, create_confirm=False):
    """Find a health facility the same way as a maintenance team: by name, or
    near the user (the browser's location) within 1, 2, 10 or 50 km."""
    lat = search[0] if search and search[0] is not None else ""
    lng = search[1] if search and search[1] is not None else ""
    try:
        radius = f"{float(search[2] if search else 2):g}"
    except (TypeError, ValueError):
        radius = "2"
    if radius not in HS_RADIUS_CHOICES:
        radius = "2"

    error_msg = P(error, role="alert",
                  style="color:var(--c-danger);font-size:0.85rem;margin:var(--space-3) 0 0;") if error else ""
    near_note = (P(_("groups.near_results").format(km=radius), cls="fmt-msg",
                   style="margin-top:var(--space-2);")
                 if lat != "" and lng != "" and results is not None else "")

    return Dialog(
        H3(_("groups.modal_hs_title")),
        P(_("groups.modal_hs_desc"), cls="fmt-desc"),
        Form(
            Div(Label(_("groups.search_name_label"), cls="label", for_="hs-q"),
                Div(Input(id="hs-q", name="q", type="search", cls="input", value=query,
                          placeholder=_("groups.search_name_placeholder"), autocomplete="off"),
                    Button(lucide("search"), " ", _("groups.search_btn"), type="button",
                           id="hs-scan-btn", cls="btn btn-primary btn-sm",
                           onclick="hsSearchByName()"),
                    cls="fmt-inline"),
                cls="fmt-section"),
            Div(Span(_("groups.search_near_you"), cls="fmt-section-title"),
                Div(Select(*[Option(f"{r} km", value=r, selected=(r == radius))
                             for r in HS_RADIUS_CHOICES],
                           id="hs-radius", name="radius_km", cls="input",
                           aria_label=_("groups.distance_label")),
                    Button(lucide("map-pin"), " ", _("groups.near_me_btn"), type="button",
                           cls="btn btn-secondary btn-sm", onclick="fillLocation()"),
                    cls="fmt-inline"),
                cls="fmt-section"),
            Input(type="hidden", id="hs-lat", name="lat", value=lat),
            Input(type="hidden", id="hs-lng", name="lng", value=lng),
            method="post",
            action=search_url,
            id="hs-search-form",
        ),
        P("", id="hs-geo-msg", cls="fmt-msg", role="status",
          data_nogeo=_("groups.no_geo"), data_needname=_("groups.search_need_name"),
          style="display:none;margin-top:var(--space-3);"),
        Div(
            Div(cls="spinner"),
            Span(_("groups.searching")),
            id="hs-loading",
            style="display:none;align-items:center;gap:10px;margin-top:var(--space-4);"
                  "padding:var(--space-3) var(--space-4);border-radius:var(--radius-card);"
                  "background:var(--primary-tint);color:var(--c-primary);"
                  "font-size:0.85rem;font-weight:500;",
        ),
        error_msg,
        Div(H5(_("groups.results_heading"), style="margin:var(--space-6) 0 0;font-size:0.9rem;"),
            near_note) if results is not None else "",
        _hs_results(results, _, search, import_url=import_url) if results is not None else "",
        Div(Button(lucide("plus"), " ", _("groups.not_in_list_btn"), type="button",
                   cls="btn btn-secondary btn-sm",
                   onclick="toggleNewFacility()", aria_controls="hs-create"),
            cls="fmt-section"),
        _new_facility_form(_, create_url, values=create_values,
                           confirm=create_confirm, open_=create_open),
        Div(Button(_("groups.close_btn"), type="button", cls="btn btn-secondary btn-sm",
                   onclick="document.getElementById('" + dialog_id + "').close()"),
            cls="fmt-actions"),
        id=dialog_id, cls="fmt-dialog",
    )


def _parse_search(q: str, lat: str, lng: str, radius_km: str):
    """Validate the dialog's search inputs. Returns (payload, search_tuple) or
    (None, search_tuple) when there is nothing to search for."""
    q = (q or "").strip()
    try:
        lat_f = float(lat) if (lat or "").strip() else None
        lng_f = float(lng) if (lng or "").strip() else None
        radius_f = min(max(float(radius_km or 2), 0.1), HS_MAX_RADIUS_KM)
    except ValueError:
        lat_f = lng_f = None
        radius_f = 2.0
    has_point = lat_f is not None and lng_f is not None and (lat_f or lng_f)
    search = (lat_f, lng_f, radius_f)
    if len(q) < 2 and not has_point:
        return None, search
    payload = {"radius_km": radius_f}
    if q:
        payload["name"] = q
    if has_point:
        payload["lat"], payload["lng"] = lat_f, lng_f
    return payload, search


def facility_coords(lat: str, lng: str) -> dict:
    """{"lat", "lng"} floats for an import payload, or {} if not given."""
    try:
        return {"lat": float(lat), "lng": float(lng)}
    except (TypeError, ValueError):
        return {}


def _search_error(_, e: Exception) -> str:
    if isinstance(e, httpx.HTTPStatusError) and e.response.status_code == 503:
        return _("groups.import_nokey")
    return _("groups.import_fail")


async def create_facility(token: str, _, values: dict) -> dict:
    """Create a facility from the "not in the list" form, inviting its admin
    if an email was given. Shared by /groups and the new-device wizard.

    Returns {"ok": True, "org": ..., "flash": ...} or
            {"ok": False, "error": ..., "results": [...] | None, "confirm": bool}.
    """
    name = (values.get("name") or "").strip()
    if not name:
        return {"ok": False, "error": _("groups.create_failed"), "results": None, "confirm": False}
    data = {
        "name": name,
        "type": values.get("type") or "clinic",
        "country": (values.get("country") or "").strip(),
        "address": (values.get("address") or "").strip(),
        "confirm_new": bool(values.get("confirm_new")),
    }
    try:
        lat, lng = float(values.get("latitude") or ""), float(values.get("longitude") or "")
        data["latitude"], data["longitude"] = lat, lng
    except ValueError:
        pass
    admin_email = (values.get("admin_email") or "").strip()
    if admin_email:
        data["admin_email"] = admin_email
        role = values.get("creator_role") or "technician"
        data["creator_role"] = "technician" if role == "admin" else role
    try:
        org = await groups_api.create_healthsite(token, data)
    except httpx.HTTPStatusError as e:
        if e.response.status_code == 409:
            # Same name already registered: show it so they can join it instead.
            existing = ""
            try:
                existing = (e.response.json().get("detail") or {}).get("existing_name", "")
            except Exception:
                pass
            try:
                found = (await groups_api.search_healthsites(token, {"name": name})).get("facilities", [])
            except Exception:
                found = []
            return {"ok": False, "confirm": True, "results": found,
                    "error": _("groups.facility_exists").format(name=existing or name)}
        msg = str(e) if e.response.status_code in (400, 422) else _("groups.create_failed")
        return {"ok": False, "error": msg, "results": None, "confirm": False}
    except Exception:
        import logging
        logging.getLogger("groups.create_facility").exception("failed to create %r", name)
        return {"ok": False, "error": _("groups.create_failed"), "results": None, "confirm": False}

    return {"ok": True, "org": org, "flash": _invite_flash(_, org, "groups.facility_created")}


def _invite_flash(_, result: dict, base_key: str) -> str:
    invited = result.get("invited")
    if not invited:
        return _(base_key)
    return _("groups.facility_invited").format(email=invited)


def _action_buttons(_):
    return Div(
        Button("＋ " + _("groups.add_org_btn"), cls="btn btn-primary",
               onclick="document.getElementById('orgDialog').showModal()"),
        Button("＋ " + _("groups.add_healthsite_btn"), cls="btn btn-secondary",
               onclick="document.getElementById('hsDialog').showModal()"),
        style="display:flex;gap:10px;flex-wrap:wrap;",
    )


def _sort_orgs(orgs):
    """Admin organizations first, then alphabetical by name."""
    return sorted(
        orgs,
        key=lambda o: (0 if o.get("role") == "admin" else 1,
                       (o.get("name") or "").strip().lower()),
    )


async def _build_page(req, token, lang, orgs, *, results=None, search=None, error="", open_hs=False, source="", requests=None,
                      invitations=None, query="", create_open=False, create_values=None, create_confirm=False):
    _ = make_t(lang)

    requests = requests or []
    if invitations is None:
        invitations = await _my_invitations(token)

    empty = Div(
        Div("🏥", style="width:56px;height:56px;background:var(--c-blue-lt);color:var(--c-primary);border-radius:50%;font-size:1.4rem;display:flex;align-items:center;justify-content:center;margin:0 auto 16px;"),
        P(_("groups.empty"), style="color:var(--c-text-3);font-size:0.9rem;text-align:center;"),
        Div(_action_buttons(_), style="margin-top:16px;display:flex;justify-content:center;"),
        style="text-align:center;padding:40px 24px;"
    )

    invitation_block = _invitation_cards(invitations, _)

    if not orgs and not requests:
        body = Div(
            _flash(req),
            invitation_block,
            empty,
            style="display:flex;flex-direction:column;gap:14px;max-width:760px;",
        )
    else:
        pills = [
            A(label, href=f"/groups?source={val}" if val else "/groups",
              cls=f"pill {'active' if source == val else ''}")
            for val, label in [
                ("", _("groups.filter_all")),
                ("app", _("groups.from_app_heading")),
                ("imported", _("groups.imported_heading")),
            ]
        ]

        def _source_matches(org_source):
            if source == "app":
                return org_source != "healthsites.io"
            if source == "imported":
                return org_source == "healthsites.io"
            return True

        shown = _sort_orgs([o for o in orgs if _source_matches(o.get("source", "app"))])
        cards_list = [_org_card(o, _) for o in shown]
        cards_list += _pending_request_cards(
            [r for r in requests if _source_matches(r.get("source", "app"))], _)

        if cards_list:
            cards = Div(*cards_list, style="display:flex;flex-direction:column;gap:12px;")
        elif orgs:
            cards = P(_("groups.no_orgs_match"),
              style="color:var(--c-text-3);font-size:0.9rem;text-align:center;padding:32px 0;")
        else:
            cards = empty

        body = Div(
            _flash(req),
            invitation_block,
            Div(*pills, cls="toolbar"),
            cards,
            style="display:flex;flex-direction:column;gap:14px;max-width:760px;",
        )

    scripts = [Script(GEOLOC_JS)]
    if open_hs:
        scripts.append(Script("document.getElementById('hsDialog') && document.getElementById('hsDialog').showModal();"))

    content = Div(
        Div(
            Div(H1(_("groups.heading"))),
            _action_buttons(_),
            style="display:flex;flex-direction:column;gap:10px;justify-content:space-between;",
            cls="page-header"
        ),
        body,
        _org_dialog(_),
        _hs_dialog(_, results=results, search=search, error=error, query=query,
                   create_open=create_open, create_values=create_values,
                   create_confirm=create_confirm),
        *scripts,
    )
    return page_shell(content, current="/groups", title=_("title.groups"), lang=lang)


@rt("/groups")
async def get(req):
    token, redirect = auth_helper.require_auth(req)
    if redirect:
        return redirect

    lang = req.session.get("lang", "en")

    try:
        await _get_me_data(token)
    except httpx.HTTPStatusError as e:
        if e.response.status_code == 401:
            auth_helper.clear_session(req)
            return RedirectResponse("/login?expired=1", status_code=302)
    except Exception:
        pass

    try:
        orgs = await groups_api.get_my_organizations(token)
    except httpx.HTTPStatusError as e:
        if e.response.status_code == 401:
            auth_helper.clear_session(req)
            return RedirectResponse("/login?expired=1", status_code=302)
        orgs = []
    except Exception:
        orgs = []

    try:
        my_requests = await groups_api.get_my_join_requests(token)
    except httpx.HTTPStatusError as e:
        if e.response.status_code == 401:
            auth_helper.clear_session(req)
            return RedirectResponse("/login?expired=1", status_code=302)
        my_requests = []
    except Exception:
        my_requests = []

    return await _build_page(req, token, lang, orgs,
                             source=req.query_params.get("source", ""),
                             requests=my_requests)


@rt("/groups/cancel-request/{request_id}")
async def cancel_request(req, request_id: str):
    token, redirect = auth_helper.require_auth(req)
    if redirect:
        return redirect
    try:
        await groups_api.cancel_join_request(token, request_id)
    except Exception:
        pass
    return RedirectResponse("/groups", status_code=303)


@rt("/groups/add-organization")
async def post(req, name: str = "", type: str = "hospital", country: str = "",
               region: str = "", address: str = "", contact_email: str = ""):
    token, redirect = auth_helper.require_auth(req)
    if redirect:
        return redirect

    data = {"name": name.strip(), "country": country.strip(), "type": type}
    if region.strip():
        data["region"] = region.strip()
    if address.strip():
        data["address"] = address.strip()
    if contact_email.strip():
        data["contact_email"] = contact_email.strip()
    try:
        await groups_api.create_healthsite(token, data)
    except Exception:
        import logging
        logging.getLogger("groups.create_healthsite").exception(
            "failed to create healthsite %r", data.get("name")
        )
    return RedirectResponse("/groups", status_code=302)


@rt("/groups/search-healthsites")
async def post(req, q: str = "", lat: str = "", lng: str = "", radius_km: str = "2"):
    token, redirect = auth_helper.require_auth(req)
    if redirect:
        return redirect

    lang = req.session.get("lang", "en")
    _ = make_t(lang)

    try:
        orgs = await groups_api.get_my_organizations(token)
    except Exception:
        orgs = []

    payload, search = _parse_search(q, lat, lng, radius_km)
    if payload is None:
        return await _build_page(req, token, lang, orgs, search=search, query=q,
                                 error=_("groups.search_need_input"), open_hs=True)
    try:
        data = await groups_api.search_healthsites(token, payload)
        return await _build_page(req, token, lang, orgs,
                                 results=data.get("facilities", []),
                                 search=search, query=q, open_hs=True)
    except Exception as e:
        err = _search_error(_, e)
    return await _build_page(req, token, lang, orgs, search=search, query=q, error=err, open_hs=True)


@rt("/groups/create-healthsite")
async def post(req, name: str = "", type: str = "clinic", country: str = "", address: str = "",
               admin_email: str = "", creator_role: str = "admin", confirm_new: str = "",
               latitude: str = "", longitude: str = ""):
    token, redirect = auth_helper.require_auth(req)
    if redirect:
        return redirect

    lang = req.session.get("lang", "en")
    _ = make_t(lang)
    values = {"name": name, "type": type, "country": country, "address": address,
              "admin_email": admin_email, "creator_role": creator_role,
              "confirm_new": confirm_new == "1", "latitude": latitude, "longitude": longitude}
    result = await create_facility(token, _, values)
    if result["ok"]:
        return RedirectResponse(f"/groups?flash={quote(result['flash'])}&ok=1", status_code=303)

    try:
        orgs = await groups_api.get_my_organizations(token)
    except Exception:
        orgs = []
    return await _build_page(req, token, lang, orgs, results=result["results"], query=name,
                             error=result["error"], open_hs=True, create_open=True,
                             create_values=values, create_confirm=result["confirm"])


@rt("/groups/invitations/{invitation_id}/accept")
async def post(req, invitation_id: str):
    token, redirect = auth_helper.require_auth(req)
    if redirect:
        return redirect
    _ = make_t(req.session.get("lang", "en"))
    try:
        result = await groups_api.accept_invitation(token, invitation_id)
    except Exception:
        return RedirectResponse(f"/groups?flash={quote(_('groups.invitation_failed'))}", status_code=303)
    msg =_("groups.invitation_accepted").format(name=result.get("name", ""))
    return RedirectResponse(f"/groups?flash={quote(msg)}&ok=1", status_code=303)


@rt("/groups/invitations/{invitation_id}/decline")
async def post(req, invitation_id: str):
    token, redirect = auth_helper.require_auth(req)
    if redirect:
        return redirect
    _ = make_t(req.session.get("lang", "en"))
    try:
        await groups_api.decline_invitation(token, invitation_id)
    except Exception:
        return RedirectResponse(f"/groups?flash={quote(_('groups.invitation_failed'))}", status_code=303)
    return RedirectResponse(f"/groups?flash={quote(_('groups.invitation_declined'))}&ok=1", status_code=303)


@rt("/groups/import-healthsite")
async def post(req, osm_id: str = "", osm_type: str = "", name: str = "",
               country: str = "", region: str = "", address: str = "",
               role: str = "technician", existing_org_id: str = "", admin_email: str = "",
               lat: str = "", lng: str = ""):
    token, redirect = auth_helper.require_auth(req)
    if redirect:
        return redirect

    lang = req.session.get("lang", "en")
    _ = make_t(lang)

    # Facility already in FixMyMedTech: join that org instead of duplicating it.
    if existing_org_id.strip():
        try:
            result = await groups_api.join_organization(
                token, existing_org_id.strip(), role=role, admin_email=admin_email.strip()
            )
            org_name = result.get("name", "")
            # Remember the clinic so the healthsite dropdown pre-selects it when
            # the user goes on to register a device.
            req.session["last_healthsite"] = existing_org_id.strip()
            msg = _("groups.join_added").format(name=org_name)
            if result.get("invited"):
                msg += " " + _("groups.admin_invited").format(email=result["invited"])
            return RedirectResponse(f"/groups?flash={quote(msg)}&ok=1", status_code=302)
        except httpx.HTTPStatusError as e:
            if e.response.status_code in (400, 409, 422):
                return RedirectResponse(f"/groups?flash={quote(str(e))}", status_code=302)
            return RedirectResponse("/groups?flash=import_error", status_code=302)
        except Exception:
            return RedirectResponse("/groups?flash=import_error", status_code=302)

    facility = {
        "osm_id": osm_id.strip(),
        "osm_type": osm_type.strip(),
        "name": name.strip(),
        "country": country.strip(),
    }
    if region.strip():
        facility["region"] = region.strip()
    if address.strip():
        facility["address"] = address.strip()
    facility.update(facility_coords(lat, lng))

    if not facility["osm_id"] or not facility["name"]:
        return RedirectResponse("/groups", status_code=302)

    try:
        result = await groups_api.import_healthsite(token, facility, role=role,
                                                    admin_email=admin_email.strip())
        if result.get("added"):
            msg = quote(_invite_flash(_, result, "groups.import_added"))
            return RedirectResponse(f"/groups?flash={msg}&ok=1", status_code=302)
        return RedirectResponse(f"/groups?flash={quote(_('groups.import_dup'))}", status_code=302)
    except httpx.HTTPStatusError as e:
        if e.response.status_code in (400, 409, 422):
            return RedirectResponse(f"/groups?flash={quote(str(e))}", status_code=302)
    except Exception:
        pass
    return RedirectResponse(f"/groups?flash={quote(_('groups.import_fail'))}", status_code=302)


async def _get_me_data(token: str):
    from config.api import _get
    return await _get("/api/auth/me", token)
