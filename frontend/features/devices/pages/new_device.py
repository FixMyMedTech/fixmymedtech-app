from urllib.parse import quote, urlparse

from fasthtml.common import *
from starlette.middleware.sessions import SessionMiddleware
from starlette.responses import RedirectResponse
import os, json, re, httpx
from dotenv import load_dotenv

load_dotenv()

# __ API imports __
import features.auth.helper as auth_helper
import features.dashboard.api as dashboard_api
import features.devices.api as devices_api
import features.faults.api as faults_api
import features.groups.api as org_api

from components import *

from i18n import t as make_t

from components import page_shell, status_badge, fmt_date
from features.groups.pages.groups_page import (
    GEOLOC_JS, _hs_dialog, _invite_flash, _parse_search, _search_error, create_facility,
    facility_coords,
)
from features.documents.components import DOCS_CSS, document_finder
import features.documents.api as docs_api
from features.documents.pages import attach_selected, attach_library_selected
from features.devices.pages.maintenance_search import maintenance_picker
from posthog_client import posthog_client
rt = APIRouter()
# ══════════════════════════════════════════════════════════════
# NEW DEVICE
# ══════════════════════════════════════════════════════════════


def _pending_label(_):
    return _("new_device.pending_approval")


# Canonical RFC 4122 UUID, exactly as printed under the QR label. Stricter than
# uuid.UUID(), which would also accept bare hex, braces and urn: forms — none of
# which appear on a label.
_UID_RE = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", re.I)


def _valid_uid(device_id) -> bool:
    """A device UID is the UUID printed on its QR label.

    The API types this as a UUID, so anything else comes back as an opaque 422
    (or a 404 on reads) and the user gets bounced around the wizard with no
    explanation. Check the shape up front instead.
    """
    if not device_id:
        return False
    return bool(_UID_RE.match(str(device_id).strip()))


def _uid_error_redirect(lang, device_id):
    """Send a malformed UID back to the scan/manual-entry page with an error.

    The UID lives in the form's action path, so the wizard cannot correct it —
    the user has to re-enter it where they got it from.
    """
    _ = make_t(lang)
    uid = str(device_id).strip()
    msg = _("new_device.invalid_uid",
            "“{uid}” is not a valid device UID. Scan the QR label or enter the UUID printed under it.")
    return RedirectResponse(
        f"/new_device?flash={quote(msg.format(uid=uid))}&uid={quote(uid)}", status_code=302)


def _default_org_id(orgs, selected: str = ""):
    """Responsible organization default: an org the user admins, else the
    healthsite they just picked. Only organizations the user is a member of
    count: a pending join request does not let them register a device."""
    members = [o for o in orgs if not o.get("pending")]
    ids = {o["id"] for o in members}
    admin_orgs = [o for o in members if o.get("role") == "admin"]
    # Prefer the user's maintenance (engineering) org, then any other admin org
    # that is not the healthsite just picked (e.g. a clinic they just created).
    for o in admin_orgs:
        if o.get("type") == "engineering":
            return o["id"]
    for o in admin_orgs:
        if o["id"] != selected:
            return o["id"]
    for o in admin_orgs:
        return o["id"]
    if selected and selected in ids:
        return selected
    return members[0]["id"] if members else ""


def _member_maintenance_orgs(orgs):
    """Engineering organizations the user is a member of: the maintenance
    dropdown offers only these. Any other team is found with the search
    pop-up, which adds the chosen one to the dropdown."""
    return [o for o in orgs
            if not o.get("pending") and (o.get("type") or "") == "engineering"]


def _member_healthsites(orgs, selected: str = ""):
    """Health sites for the healthsite dropdown: the user's hospitals, clinics,
    health centres and labs, never an engineering (maintenance or
    manufacturer) group. Pending join requests are always clinics joined from
    the healthsite search, so they stay. The clinic just picked or imported
    (`selected`) is kept whatever its type."""
    return [o for o in orgs
            if (o.get("type") or "") != "engineering" or str(o.get("id")) == str(selected)]


async def _orgs_with_pending(token, orgs):
    """Membership orgs plus any org the user has a pending join request for.

    A pending requester may register a device in that clinic but cannot list the
    org's devices yet, so the org is offered but marked as awaiting approval.
    """
    try:
        pending = await org_api.get_my_join_requests(token)
    except Exception:
        return orgs
    member_ids = {o["id"] for o in orgs}
    merged = list(orgs)
    for r in pending:
        if r.get("organization_id") in member_ids:
            continue
        merged.append({
            "id": r.get("organization_id"),
            "name": r.get("organization_name"),
            "role": r.get("role"),
            "pending": True,
        })
    return merged


@rt("/new_device")
async def get(req):
    token, redirect = auth_helper.require_auth(req)
    if redirect: return redirect

    lang = req.session.get("lang", "en")
    _ = make_t(lang)

    try:
        org = await org_api.get_my_organizations(token)

# A rejected UID comes back as ?flash=…&uid=…, rendered under the manual
        # entry field with the same alert the login page uses on a bad submit.
        flash = req.query_params.get("flash", "")
        bad_uid = req.query_params.get("uid", "")

        content = Div(
                Div(
                    Script(src="https://cdnjs.cloudflare.com/ajax/libs/html5-qrcode/2.3.8/html5-qrcode.min.js"),
                    Div(lucide("scan"), cls="empty-ico", style="margin:0 auto 16px;"),
                    H2(_("new_device.scan_heading")),
                    P(_("new_device.scan_desc"), style="margin-top:8px;"),
                    qr_scanner_component(target_url="/scan-result", lang=lang,
                                         error=flash, value=bad_uid),
                    style="text-align:center;padding:60px 40px;"
                ),
                style="max-width:440px;margin:80px auto;"
            )
        
        return page_shell(content, current="/new_device", title=_("title.new_device"), lang=lang)

    except httpx.HTTPStatusError as e:
        if e.response.status_code == 401:
            auth_helper.clear_session(req)
            return RedirectResponse("/login?expired=1", status_code=302)
        return page_shell(
                Div(
                    Div(lucide("alert"), cls="empty-ico",
                        style="background:var(--danger-tint);color:var(--danger);margin:0 auto 16px;"),
                    H2(_("new_device.access_denied")),
                    P(_("new_device.access_msg")),
                    style="text-align:center;padding:60px 24px;"
                ),
                current="/new_device",
                title=_("title.new_device"),
                lang=lang
            )
    except Exception:
        return page_shell(
                Div(
                    Div(lucide("alert"), cls="empty-ico",
                        style="background:var(--danger-tint);color:var(--danger);margin:0 auto 16px;"),
                    H2(_("new_device.access_denied")),
                    P(_("new_device.access_msg")),
                    style="text-align:center;padding:60px 24px;"
                ),
                current="/new_device",
                title=_("title.new_device"),
                lang=lang
            )

@rt("/scan-result")
async def get(req, code: str = ""):
    token, redirect = auth_helper.require_auth(req)
    if redirect: return redirect

    lang = req.session.get("lang", "en")
    _ = make_t(lang)

    parsed = urlparse(code)
    parts = [p for p in parsed.path.split("/") if p]
    device_id = parts[-1] if parts else code

    if not _valid_uid(device_id):
        return _uid_error_redirect(lang, device_id)

    try:
        existing = await devices_api.get_device_public(device_id)
        if existing:
            d = existing.get("device", {})
            content = Div(
                Div(lucide("check"), cls="empty-ico",
                    style="background:var(--ok-tint);color:var(--ok);margin:0 auto 16px;"),
                H2(_("new_device.already_heading")),
                P(_("new_device.already_msg"), style="margin-top:8px;"),
                Div(
                    A(_("new_device.view_device"), href=f"/d/{device_id}", cls="btn btn-primary"),
                    A(_("new_device.scan_another"), href="/new_device", cls="btn btn-secondary"),
                    style="display:flex;gap:10px;justify-content:center;margin-top:20px;"
                ),
                Form(
                    Input(type="hidden", id="loc-lat", name="latitude"),
                    Input(type="hidden", id="loc-lng", name="longitude"),
                    Button(
                        lucide("map-pin"), " ", _("new_device.capture_location"),
                        type="button", cls="btn btn-secondary btn-sm",
                        onclick="getLocation()",
                        style="margin-top:16px;"
                    ),
                    Script("""
                    function getLocation() {
                        if (!navigator.geolocation) { alert('Geolocation not supported'); return; }
                        navigator.geolocation.getCurrentPosition((pos) => {
                            document.getElementById('loc-lat').value = pos.coords.latitude;
                            document.getElementById('loc-lng').value = pos.coords.longitude;
                            document.getElementById('loc-form').submit();
                        }, (err) => alert('Geolocation error: ' + err.message));
                    }
                    """),
                    id="loc-form",
                    method="post", action=f"/device/{device_id}/location",
                ) if d.get("latitude") is None or d.get("longitude") is None else "",
                style="text-align:center;padding:60px 40px;"
            )
            return page_shell(content, current="/new_device", title=_("title.already_registered"), lang=lang)
    except httpx.HTTPStatusError as e:
        if e.response.status_code in (404, 422):
            return RedirectResponse(f"/device/{device_id}/new")
        if e.response.status_code == 401:
            auth_helper.clear_session(req)
            return RedirectResponse("/login?expired=1", status_code=302)

    return RedirectResponse(f"/device/{device_id}/new")


@rt("/device/{device_id}/new")
async def get(req, device_id: str, selected: str = ""):
    token, redirect = auth_helper.require_auth(req)
    if redirect: return redirect

    lang = req.session.get("lang", "en")
    _ = make_t(lang)

    # Pre-select the healthsite picked in the healthsites.io import menu, unless
    # the URL overrides it.
    if not selected:
        selected = req.session.get("last_healthsite", "") or ""

    # Don't open a wizard that can only fail on submit.
    if not _valid_uid(device_id):
        return _uid_error_redirect(lang, device_id)

    try:
        await devices_api.get_device_public(device_id)
        return RedirectResponse(f"/device/{device_id}", status_code=303)
    except httpx.HTTPStatusError as e:
        if e.response.status_code not in (404, 422):
            raise
    except Exception:
        pass

    try:
        orgs = await org_api.get_my_organizations(token)
        orgs = await _orgs_with_pending(token, orgs)
    except httpx.HTTPStatusError as e:
        if e.response.status_code == 401:
            auth_helper.clear_session(req)
            return RedirectResponse("/login?expired=1", status_code=302)
        raise

    form = _device_form(lang, device_id, orgs, selected=selected)
    return _build_page(req, lang, device_id, form, orgs,
                       selected=selected)


def _wizard_script(device_id: str, step_tmpl: str):
    js = """
(function () {
    const KEY = @@STEP_KEY@@;
    const TMPL = @@STEP_TMPL@@;
    const stepEls = Array.from(document.querySelectorAll('[data-step]'));
    const total = stepEls.length;
    const form = document.getElementById('device-form');
    const backBtn = document.getElementById('step-back');
    const nextBtn = document.getElementById('step-next');
    const regBtn = document.getElementById('step-register');
    const labelEl = document.getElementById('step-label');
    if (!form || !stepEls.length) return;

    function fmt(n) { return String(TMPL).replace('{c}', n).replace('{n}', total); }

    function persistStep() {
        try { sessionStorage.setItem(KEY + '.step', String(current)); } catch (e) {}
    }

    function show(n) {
        n = Math.min(Math.max(1, n), total);
        current = n;
        stepEls.forEach(function (el, i) { el.style.display = (i + 1 === n) ? '' : 'none'; });
        labelEl.textContent = fmt(n);
        backBtn.style.display = (n === 1) ? 'none' : '';
        nextBtn.style.display = (n === total) ? 'none' : '';
        regBtn.style.display = (n === total) ? '' : 'none';
        persistStep();
        window.scrollTo({ top: form.getBoundingClientRect().top + window.scrollY - 60, behavior: 'smooth' });
    }

    function save() {
        try {
            const d = {};
            form.querySelectorAll('input[name],select[name],textarea[name]').forEach(function (el) {
                if (el.type === 'file') return;
                d[el.name] = (el.type === 'checkbox') ? (el.checked ? 'on' : '') : el.value;
            });
            sessionStorage.setItem(KEY, JSON.stringify(d));
        } catch (e) {}
    }

    let current = 1;
    let savedResponsible = '';
    try {
        const s = sessionStorage.getItem(KEY + '.step');
        if (s) current = parseInt(s, 10) || 1;
        const raw = sessionStorage.getItem(KEY);
        if (raw) {
            const d = JSON.parse(raw);
            const skipHs = new URLSearchParams(location.search).has('selected');
            Object.keys(d).forEach(function (name) {
                if (name === 'healthsite_id' && skipHs) return;
                const el = form.elements[name];
                if (!el || el.type === 'file') return;
                try {
                    if (el.type === 'checkbox') el.checked = d[name] === 'on';
                    else el.value = d[name];
                } catch (e2) {}
            });
            savedResponsible = d.organization_id || '';
        }
    } catch (e) {}

    // Responsible organization: the user's own organizations (from the server)
    // plus the healthsite and maintenance team chosen above, which may be
    // organizations the user does not belong to.
    function syncResponsible(preferred) {
        const sel = form.elements['organization_id'];
        if (!sel) return;
        const want = preferred || sel.value;
        Array.from(sel.options).forEach(function (o) { if (o.dataset.extra) o.remove(); });
        const have = new Set(Array.from(sel.options).map(function (o) { return o.value; }));
        ['healthsite_id', 'organization_maintenance_id'].forEach(function (name) {
            const src = form.elements[name];
            if (!src || !src.value || have.has(src.value)) return;
            const o = new Option(src.options[src.selectedIndex].text, src.value);
            o.dataset.extra = '1';
            sel.add(o);
            have.add(src.value);
        });
        if (want && have.has(want)) sel.value = want;
        else if (sel.options.length && !have.has(sel.value)) sel.selectedIndex = 0;
    }
    syncResponsible(savedResponsible);
    ['healthsite_id', 'organization_maintenance_id'].forEach(function (name) {
        const src = form.elements[name];
        if (src) src.addEventListener('change', function () { syncResponsible(); save(); });
    });

    // A healthsite search/import reloads the page (full navigation) after the
    // user may already have picked a photo on step 2. Browsers clear file
    // inputs on reload, so restore the compressed photo cached in sessionStorage.
    try {
        const rawPhoto = sessionStorage.getItem(KEY + '.photo');
        if (rawPhoto) {
            const p = JSON.parse(rawPhoto);
            const input = document.getElementById('photo-file');
            if (p && p.data && input) {
                fetch(p.data).then(function (r) { return r.blob(); }).then(function (blob) {
                    try {
                        const dt = new DataTransfer();
                        dt.items.add(new File([blob], p.name || 'device_photo.jpg',
                                              { type: blob.type || 'image/jpeg' }));
                        input.files = dt.files;
                        const img = document.getElementById('photo-preview');
                        if (img) { img.src = p.data; img.style.display = 'inline-block'; }
                    } catch (e2) {}
                }).catch(function () {});
            }
        }
    } catch (e) {}

    show(current);
    form.addEventListener('input', save);
    form.addEventListener('change', save);
    form.addEventListener('submit', function () {
        try { sessionStorage.removeItem(KEY + '.photo'); } catch (e) {}
    });
    window.fmmSavePhoto = function (blob, name) {
        try {
            const reader = new FileReader();
            reader.onload = function () {
                try {
                    sessionStorage.setItem(KEY + '.photo',
                        JSON.stringify({ name: name, data: reader.result }));
                } catch (e) {}
            };
            reader.readAsDataURL(blob);
        } catch (e) {}
    };
    window.wStep = function (delta) {
        show(current + delta);
    };
})();
"""
    return (js.replace("@@STEP_KEY@@", json.dumps(f"fmm_new_{device_id}"))
             .replace("@@STEP_TMPL@@", json.dumps(step_tmpl)))


CAT_PICKER_CSS = """
.cat-pick { position:relative; }
.cat-pick-btn { display:flex; align-items:center; gap:10px; width:100%; text-align:left; cursor:pointer; }
.cat-pick-btn .cat-pick-label { flex:1; min-width:0; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
.cat-pick-btn.is-empty .cat-pick-label { color:var(--c-text-3); }
.cat-pick-ico { display:inline-flex; color:var(--primary); flex-shrink:0; }
.cat-pick-ico svg, .cat-pick-chev svg { width:18px; height:18px; }
.cat-pick-chev { display:inline-flex; color:var(--c-text-3); }
.cat-pick-list { position:absolute; z-index:40; left:0; right:0; top:calc(100% + 4px); max-height:320px;
  overflow-y:auto; background:var(--c-surface); border:1px solid var(--c-border);
  border-radius:var(--radius-panel, 12px); box-shadow:var(--shadow-float); padding:6px; }
.cat-pick-opt { display:flex; align-items:center; gap:10px; width:100%; padding:9px 10px; border:0;
  background:none; border-radius:8px; text-align:left; font:inherit; color:var(--c-text); cursor:pointer; }
.cat-pick-opt:hover, .cat-pick-opt:focus-visible { background:var(--primary-tint); outline:none; }
.cat-pick-opt[aria-selected="true"] { background:var(--primary-tint); font-weight:600; }
.cat-pick-native { position:absolute; width:1px; height:1px; opacity:0; pointer-events:none; }
"""

CAT_PICKER_JS = """
(function () {
    const sel = () => document.getElementById('category');
    const btn = () => document.getElementById('category-btn');
    const list = () => document.getElementById('category-list');
    function open(on) {
        list().hidden = !on;
        btn().setAttribute('aria-expanded', on ? 'true' : 'false');
        if (on) {
            const cur = list().querySelector('[aria-selected="true"]') || list().querySelector('.cat-pick-opt');
            if (cur) { cur.focus(); cur.scrollIntoView({ block: 'nearest' }); }
        }
    }
    // Show the native select's value on the button (also after the wizard
    // restores saved fields, which sets the value without an event).
    window.catSync = function () {
        const v = sel().value;
        let chosen = null;
        list().querySelectorAll('.cat-pick-opt').forEach(function (o) {
            const on = o.dataset.value === v && v !== '';
            o.setAttribute('aria-selected', on ? 'true' : 'false');
            if (on) chosen = o;
        });
        const b = btn();
        const ico = b.querySelector('.cat-pick-ico'), label = b.querySelector('.cat-pick-label');
        if (chosen) {
            ico.innerHTML = chosen.querySelector('.cat-pick-ico').innerHTML;
            label.textContent = chosen.querySelector('.cat-pick-label').textContent;
            b.classList.remove('is-empty');
        } else {
            label.textContent = sel().options[0].text;
            b.classList.add('is-empty');
        }
    };
    window.catToggle = function () { open(list().hidden); };
    window.catChoose = function (o) {
        sel().value = o.dataset.value;
        sel().dispatchEvent(new Event('change', { bubbles: true }));
        open(false);
        btn().focus();
    };
    document.addEventListener('click', function (e) {
        if (!e.target.closest('.cat-pick') && !list().hidden) open(false);
    });
    document.addEventListener('keydown', function (e) {
        if (list().hidden) return;
        if (e.key === 'Escape') { open(false); btn().focus(); return; }
        if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
            e.preventDefault();
            const opts = Array.from(list().querySelectorAll('.cat-pick-opt'));
            const i = opts.indexOf(document.activeElement);
            const n = e.key === 'ArrowDown' ? Math.min(i + 1, opts.length - 1) : Math.max(i - 1, 0);
            opts[n].focus();
        }
    });
    catSync();
    window.addEventListener('load', catSync);
})();
"""


def _device_form(lang, device_id: str, orgs, selected: str = ""):
    _ = make_t(lang)

    from features.devices.static.guides import GUIDES, CATEGORY_FALLBACKS

    # (slug, title) in the order shown. The native select stays the form field
    # (the wizard saves and restores it, autoName reads it); the icon list is
    # what the user sees, because an <option> cannot hold an icon.
    cats = [(g["slug"], (g.get(lang) or g).get("title") or g["slug"]) for g in GUIDES]
    cats.append(("other", CATEGORY_FALLBACKS.get("other", {}).get(lang, "Other")))
    cat_placeholder = _("new_device.category_placeholder")
    cat_options = [Option(cat_placeholder, value="")] + [
        Option(title, value=slug, data_first=title.split()[0] if title else "")
        for slug, title in cats
    ]
    cat_picker = Div(
        Button(Span(lucide("devices"), cls="cat-pick-ico"), Span(cat_placeholder, cls="cat-pick-label"),
               Span(lucide("chevron-down"), cls="cat-pick-chev"),
               type="button", id="category-btn", cls="input cat-pick-btn",
               aria_haspopup="listbox", aria_expanded="false", onclick="catToggle()"),
        Div(*[Button(Span(lucide(CATEGORY_ICONS.get(slug, "devices")), cls="cat-pick-ico"),
                     Span(title, cls="cat-pick-label"),
                     type="button", role="option", cls="cat-pick-opt", data_value=slug,
                     onclick="catChoose(this)")
              for slug, title in cats],
            id="category-list", cls="cat-pick-list", role="listbox", hidden=True),
        Select(*cat_options, id="category", name="category_id", cls="cat-pick-native",
               onchange="autoName();catSync()", tabindex="-1", aria_hidden="true"),
        Style(CAT_PICKER_CSS), Script(CAT_PICKER_JS),
        cls="cat-pick",
    )

    default_org = _default_org_id(orgs, selected)
    # Only organizations the user is a member of, whatever their role there.
    org_options = [
        Option(o["name"], value=o["id"], selected=(o["id"] == default_org))
        for o in orgs if not o.get("pending")
    ]
    maint_orgs = _member_maintenance_orgs(orgs)
    # Pre-select the user's own workshop, so an engineer registering their
    # team's devices doesn't have to pick it. Otherwise: no maintenance.
    default_maint = str(maint_orgs[0]["id"]) if maint_orgs else ""
    maint_options = [Option(_("new_device.no_maintenance_org"), value="",
                            selected=(default_maint == ""))]
    maint_options += [
        Option(o.get("name", ""), value=str(o["id"]), selected=(str(o["id"]) == default_maint))
        for o in maint_orgs
    ]
    hs_options = [Option(_("new_device.select_healthsite"), value="")]
    for o in _member_healthsites(orgs, selected):
        label = (
            f"{o['name']} · {_pending_label(_)}" if o.get("pending") else o["name"]
        )
        hs_options.append(Option(label, value=o["id"], selected=(o["id"] == selected)))

    step_back = _("new_device.wizard_back")
    step_next = _("new_device.wizard_next")
    step_script = _wizard_script(device_id, _("new_device.wizard_step"))

    return Form(
        A(_("new_device.back"), href="/devices",
        style="font-size:0.875rem;color:var(--c-text-3);text-decoration:none;margin-bottom:20px;display:inline-block;"),
        H1(_("new_device.add_heading"), style="margin-bottom:4px;"),
        P(_("new_device.add_desc"), style="margin-bottom:20px;"),
        Div(
            H3(_("new_device.basic_info"), style="font-size:1rem;margin-bottom:14px;color:var(--c-text-2);"),
            Div(
                Div(Label(_("new_device.category_label"), cls="label", for_="category-btn"),
                    cat_picker,
                    cls="form-group"),
                Div(Label(_("new_device.manufacturer_label"), cls="label", for_="manufacturer"),
                    Input(id="manufacturer", name="manufacturer", cls="input",
                        placeholder=_("new_device.manufacturer_placeholder"),
                        oninput="autoName()"),
                    cls="form-group"),
                cls="form-row"
            ),
            Div(
                Div(Label(_("new_device.model_label"), cls="label", for_="model"),
                    Input(id="model", name="model", cls="input",
                        placeholder=_("new_device.model_placeholder"),
                        oninput="autoName()"),
                    cls="form-group"),
                Div(Label(_("new_device.serial_label"), cls="label"),
                    Input(name="serial_number", cls="input", placeholder=_("new_device.serial_placeholder")),
                    cls="form-group"),
                cls="form-row"
            ),
            Div(
                Div(Label(_("new_device.name_label"), cls="label", for_="device-name"),
                    Input(id="device-name", name="name", value=_("new_device.name_unknown"),
                        cls="input", oninput="onNameEdited()",
                        data_unknown=_("new_device.name_unknown"),
                        aria_describedby="device-name-hint"),
                    P(_("new_device.name_hint"), id="device-name-hint",
                      style="font-size:0.78rem;color:var(--c-text-3);margin:4px 0 0;"),
                    cls="form-group"),
                Div(Label(_("new_device.year_label"), cls="label"),
                    Input(name="manufacture_year", type="number", cls="input",
                        placeholder=_("new_device.year_placeholder"), min="1990", max="2030"),
                    cls="form-group"),
                Script("""
                let nameEdited = false;
                function onNameEdited() { nameEdited = true; }
                function autoName() {
                    if (nameEdited) return;
                    const cat = document.getElementById('category').selectedOptions[0];
                    const cw = (cat && cat.dataset.first) ? cat.dataset.first.trim() : '';
                    const m = document.getElementById('manufacturer').value.trim();
                    const mo = document.getElementById('model').value.trim();
                    const input = document.getElementById('device-name');
                    input.value = [cw, m, mo].filter(Boolean).join(' ') || input.dataset.unknown;
                }
                """),
                cls="form-row"
            ),
            cls="card", style="margin-bottom:14px;", data_step="1"
        ),
        Div(
            H3(_("new_device.photo"), style="font-size:1rem;margin-bottom:14px;color:var(--c-text-2);"),
            P(_("new_device.photo_desc"), style="font-size:0.85rem;color:var(--c-text-3);margin-bottom:14px;"),
            Div(
                Div(
                    Button(_("new_device.photo_take_label"), type="button", id="open-camera",
                           cls="btn btn-secondary", onclick="openCamera()"),
                    Button(_("new_device.photo_capture_label"), type="button", id="capture-photo",
                           cls="btn btn-primary", style="display:none;", onclick="capturePhoto()"),
                    Button(_("new_device.photo_close_label"), type="button", id="close-camera",
                           cls="btn btn-secondary", style="display:none;", onclick="stopCamera()"),
                    style="display:flex;gap:10px;margin-bottom:10px;"
                ),
                Video(id="camera-view", autoplay=True, playsinline=True, muted=True,
                      style="display:none;width:100%;max-height:280px;border-radius:8px;margin-bottom:10px;background:#000;"),
                Div(
                    Div(Label(_("new_device.photo_choose_label"), cls="label", for_="photo-file"),
                        Input(type="file", id="photo-file", name="photo",
                              accept="image/*", cls="input",
                              onchange="previewPhoto(this)"),
                        cls="form-group"),
                ),
                Div(
                    Img(id="photo-preview", alt="", style="display:none;max-width:100%;max-height:220px;border-radius:8px;margin-top:10px;"),
                    style="text-align:center;"
                ),
                Script("""
                let cameraStream = null;

                function openCamera() {
                    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
                        alert('Camera not supported in this browser');
                        return;
                    }
                    navigator.mediaDevices.getUserMedia({
                        video: { facingMode: { ideal: 'environment' } },
                        audio: false
                    }).then((stream) => {
                        cameraStream = stream;
                        const video = document.getElementById('camera-view');
                        video.srcObject = stream;
                        video.style.display = 'block';
                        video.play();
                        document.getElementById('open-camera').style.display = 'none';
                        document.getElementById('capture-photo').style.display = 'inline-block';
                        document.getElementById('close-camera').style.display = 'inline-block';
                    }).catch((err) => alert('Camera error: ' + err.message));
                }

                function stopCamera() {
                    if (cameraStream) {
                        cameraStream.getTracks().forEach(function (t) { t.stop(); });
                        cameraStream = null;
                    }
                    const video = document.getElementById('camera-view');
                    video.srcObject = null;
                    video.style.display = 'none';
                    document.getElementById('open-camera').style.display = 'inline-block';
                    document.getElementById('capture-photo').style.display = 'none';
                    document.getElementById('close-camera').style.display = 'none';
                }

                function capturePhoto() {
                    const video = document.getElementById('camera-view');
                    const canvas = document.createElement('canvas');
                    canvas.width = video.videoWidth;
                    canvas.height = video.videoHeight;
                    canvas.getContext('2d').drawImage(video, 0, 0);
                    canvas.toBlob(function (blob) {
                        if (!blob) return;
                        fmmCompressImage(new File([blob], 'camera_photo.jpg', { type: 'image/jpeg' }), 1024, 0.8)
                            .then(function (cb) {
                                fmmSetFiles(document.getElementById('photo-file'), cb, 'camera_photo.jpg');
                                if (window.fmmSavePhoto) window.fmmSavePhoto(cb, 'camera_photo.jpg');
                                const img = document.getElementById('photo-preview');
                                img.src = URL.createObjectURL(cb);
                                img.style.display = 'inline-block';
                                stopCamera();
                            }).catch(function () { stopCamera(); });
                    }, 'image/jpeg', 0.92);
                }

                function previewPhoto(input) {
                    if (input.files && input.files[0]) {
                        const img = document.getElementById('photo-preview');
                        const reader = new FileReader();
                        reader.onload = function (e) {
                            img.src = e.target.result;
                            img.style.display = 'inline-block';
                        };
                        reader.readAsDataURL(input.files[0]);
                        fmmCompressImage(input.files[0], 1024, 0.8).then(function (blob) {
                            const name = input.files[0].name.replace(/\\.[^.]+$/, '') + '.jpg';
                            fmmSetFiles(input, blob, name);
                            if (window.fmmSavePhoto) window.fmmSavePhoto(blob, name);
                        }).catch(function () {});
                    }
                }
                """),
                cls="form-group",
            ),
            cls="card", style="margin-bottom:14px;", data_step="2"
        ),
        Div(
            H3(_("new_device.location"), style="font-size:1rem;margin-bottom:14px;color:var(--c-text-2);"),
            Div(
                Div(
                    Button(
                        lucide("map-pin"), " ", _("new_device.capture_location"),
                        type="button", cls="btn btn-secondary btn-sm",
                        onclick="captureLoc()",
                        style="align-self:flex-start;white-space:nowrap;flex-centre:0;"
                    ),
                ),
                Div(
                    Div(Label(_("new_device.latitude"), cls="label", for_="loc-lat"),
                        Input(id="loc-lat", name="latitude", cls="input",
                              placeholder=_("new_device.latitude_placeholder")),
                        cls="form-group"),
                    Div(Label(_("new_device.longitude"), cls="label", for_="loc-lng"),
                        Input(id="loc-lng", name="longitude", cls="input",
                              placeholder=_("new_device.longitude_placeholder")),
                        cls="form-group"),
                    # style="display:flex;gap:14px;align-items:flex-centre;"
                    cls="form-row",
                ),
                Script("""
                function captureLoc() {
                    if (!navigator.geolocation) { alert('Geolocation not supported'); return; }
                    navigator.geolocation.getCurrentPosition((pos) => {
                        document.getElementById('loc-lat').value = pos.coords.latitude;
                        document.getElementById('loc-lng').value = pos.coords.longitude;
                        const f = document.getElementById('device-form');
                        if (f) f.dispatchEvent(new Event('input', { bubbles: true }));
                    }, (err) => alert('Geolocation error: ' + err.message));
                }
                """),
                cls="form-group",
            ),
            Div(
                Div(
                    Div(Label(_("new_device.healthsite_label"), cls="label", for_="healthsite_id"),
                        Select(*hs_options, id="healthsite_id", name="healthsite_id", cls="input"),
                        Button(lucide("search"), " ", _("new_device.search_healthsite_btn"), type="button",
                                                        cls="btn btn-secondary btn-sm",
                                                        onclick="document.getElementById('hsDialog').showModal()",
                                                        style="white-space:nowrap;flex-shrink:0;gap:10px;margin-top:8px;"),
                        cls="form-group"),
                    Div(Label(_("new_device.location_label"), cls="label"),
                        Input(name="location", cls="input", placeholder=_("new_device.location_placeholder")),
                        cls="form-group"),
                    cls="form-row"
                ),
                cls="form-group"
            ),
            Div(
                Div(Label(_("device_detail.maintenance_org"), cls="label",
                          for_="organization_maintenance_id"),
                    Select(*maint_options, id="organization_maintenance_id",
                           name="organization_maintenance_id", cls="input"),
                    P(_("new_device.maintenance_org_hint"),
                      style="font-size:0.8rem;color:var(--c-text-3);margin-top:4px;"),
                    *maintenance_picker(_, "organization_maintenance_id",
                                        storage_key=f"fmm_new_{device_id}.maint"),
                    cls="form-group"),
                Div(Label(_("new_device.org_label"), cls="label", for_="organization_id"),
                    Select(*org_options, id="organization_id", name="organization_id", cls="input"),
                    P(_("new_device.org_hint"),
                      style="font-size:0.8rem;color:var(--c-text-3);margin-top:4px;"),
                    cls="form-group"),
                cls="form-row"
            ),
            cls="card", style="margin-bottom:14px;", data_step="3"
        ),
        Div(
            H3(_("new_device.acquisition_optional"), style="font-size:1rem;margin-bottom:14px;color:var(--c-text-2);"),
            Div(
                Div(Label(_("new_device.acquisition_label"), cls="label"),
                    Select(Option(_("new_device.acquisition_purchased"), value="purchased"),
                        Option(_("new_device.acquisition_donated"), value="donated"),
                        Option(_("new_device.acquisition_leased"), value="leased"),
                        name="acquisition_type", cls="input"),
                    cls="form-group"),
                Div(Label(_("new_device.acquisition_date"), cls="label"),
                    Input(name="acquisition_date", type="date", cls="input"),
                    cls="form-group"),
                cls="form-row"
            ),
            Div(
                Div(Label(_("new_device.status_label"), cls="label"),
                    Select(Option(_("new_device.status_operational"), value="operational"),
                        Option(_("new_device.status_fault"), value="fault"),
                        Option(_("new_device.status_decommissioned"), value="decommissioned"),
                        Option(_("new_device.status_maintenance"), value="maintenance"),
                        name="status", cls="input"),
                    cls="form-group"),
            ),
            Div(
                Div(Label(_("new_device.last_maintenance"), cls="label"),
                    Input(name="last_maintenance", type="date", cls="input"),
                    cls="form-group"),
                Div(Label(_("new_device.next_maintenance"), cls="label"),
                    Input(name="next_maintenance", type="date", cls="input"),
                    cls="form-group"),
                cls="form-row"
            ),
            cls="card", style="margin-bottom:14px;", data_step="4"
        ),
        Div(
            H3(_("new_device.notes"), style="font-size:1rem;margin-bottom:14px;color:var(--c-text-2);"),
            Div(Textarea(name="notes", cls="input", placeholder=_("new_device.notes_placeholder"), rows="3"),
                cls="form-group"),
            cls="card", style="margin-bottom:14px;", data_step="5"
        ),
        # Optional: attach documents while registering. One search covers the
        # FixMyMedTech library and iFixit; a PDF can be uploaded when neither
        # has it.
        Div(
            Style(DOCS_CSS),
            H3(_("docs.finder_heading"), style="font-size:1rem;margin-bottom:6px;color:var(--c-text-2);"),
            document_finder(_, lang),
            cls="card", style="margin-bottom:14px;", data_step="5"
        ),
        Div(
            Button(step_back, id="step-back", type="button", cls="btn btn-secondary",
                   onclick="wStep(-1)", style="display:none;"),
            Div(
                A(_("new_device.cancel"), href="/devices", cls="btn btn-secondary"),
                Span(id="step-label", style="font-size:0.875rem;color:var(--c-text-3);font-weight:600;"),
                Button(step_next, id="step-next", type="button", cls="btn btn-primary",
                       onclick="wStep(1)"),
                Button(_("new_device.register"), id="step-register", type="submit", cls="btn btn-primary",
                       style="display:none;"),
                style="display:flex;gap:10px;align-items:center;flex-wrap:wrap;"
            ),
            style="display:flex;justify-content:space-between;align-items:center;gap:10px;"
        ),
        Script(step_script),
        id="device-form",
        method="post", action=f"/device/{device_id}/new",
        enctype="multipart/form-data",
        style="max-width:720px;"
    )


def _build_page(req, lang, device_id, form, orgs, *, results=None, search=None, error="",
                open_hs=False, selected="", query="", create_open=False, create_values=None,
                create_confirm=False):
    _ = make_t(lang)

    flash = ""
    f = req.query_params.get("flash")
    ok = req.query_params.get("ok")
    if f:
        flash = Div(f, style="color:{};font-size:0.875rem;margin-bottom:14px;".format(
            "var(--c-green)" if ok == "1" else "var(--c-danger)"))

    scripts = [Script(GEOLOC_JS)]
    if open_hs:
        scripts.append(Script("document.getElementById('hsDialog') && document.getElementById('hsDialog').showModal();"))

    content = Div(
        flash,
        Div(form),
        _hs_dialog(_, results=results, search=search, error=error,
                   search_url=f"/device/{device_id}/new/search-healthsites",
                   import_url=f"/device/{device_id}/new/import-healthsite",
                   create_url=f"/device/{device_id}/new/create-healthsite",
                   dialog_id="hsDialog", query=query,
                   create_open=create_open, create_values=create_values,
                   create_confirm=create_confirm),
        *scripts,
    )
    return page_shell(content, current=f"/device/{device_id}/new", title=_("title.add_device"), lang=lang)


async def _form_and_orgs(req, token, lang, device_id):
    """The wizard form and the user's orgs, for re-rendering with the dialog open.
    Returns (form, orgs, redirect); redirect is set when the session expired."""
    try:
        orgs = await org_api.get_my_organizations(token)
        orgs = await _orgs_with_pending(token, orgs)
    except httpx.HTTPStatusError as e:
        if e.response.status_code == 401:
            auth_helper.clear_session(req)
            return None, None, RedirectResponse("/login?expired=1", status_code=302)
        orgs = []
    except Exception:
        orgs = []
    form = _device_form(lang, device_id, orgs,
                        selected=req.session.get("last_healthsite", "") or "")
    return form, orgs, None


@rt("/device/{device_id}/new/search-healthsites")
async def post(req, device_id: str, q: str = "", lat: str = "", lng: str = "", radius_km: str = "2"):
    token, redirect = auth_helper.require_auth(req)
    if redirect: return redirect

    lang = req.session.get("lang", "en")
    _ = make_t(lang)

    form, orgs, redirect = await _form_and_orgs(req, token, lang, device_id)
    if redirect: return redirect

    payload, search = _parse_search(q, lat, lng, radius_km)
    if payload is None:
        return _build_page(req, lang, device_id, form, orgs, search=search, query=q,
                           error=_("groups.search_need_input"), open_hs=True)
    try:
        data = await org_api.search_healthsites(token, payload)
        return _build_page(req, lang, device_id, form, orgs,
                           results=data.get("facilities", []),
                           search=search, query=q, open_hs=True)
    except Exception as e:
        err = _search_error(_, e)
    return _build_page(req, lang, device_id, form, orgs, search=search, query=q,
                       error=err, open_hs=True)


def _select_and_return(req, device_id: str, org_id: str, flash: str, ok: bool = True):
    """Back to the wizard with `org_id` pre-selected as the healthsite."""
    req.session["last_healthsite"] = org_id
    return RedirectResponse(
        f"/device/{device_id}/new?selected={quote(org_id)}&flash={quote(flash)}"
        + ("&ok=1" if ok else ""),
        status_code=302)


@rt("/device/{device_id}/new/import-healthsite")
async def post(req, device_id: str, osm_id: str = "", osm_type: str = "", name: str = "",
               country: str = "", region: str = "", address: str = "",
               role: str = "technician", existing_org_id: str = "", admin_email: str = "",
               lat: str = "", lng: str = ""):
    token, redirect = auth_helper.require_auth(req)
    if redirect: return redirect

    lang = req.session.get("lang", "en")
    _ = make_t(lang)

    # Facility already on the platform: ask to join it instead of duplicating.
    # A pending requester can already register a device there.
    if existing_org_id.strip():
        org_id = existing_org_id.strip()
        try:
            result = await org_api.join_organization(token, org_id, role=role,
                                                     admin_email=admin_email.strip())
            msg = _("groups.join_added").format(name=result.get("name", ""))
            if result.get("invited"):
                msg += " " + _("groups.admin_invited").format(email=result["invited"])
            return _select_and_return(req, device_id, org_id, msg)
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 409:
                # Already a member or already requested: just select it.
                return _select_and_return(req, device_id, org_id, str(e), ok=False)
            if e.response.status_code in (400, 422):
                # e.g. no administrator yet and no email given
                return RedirectResponse(
                    f"/device/{device_id}/new?flash={quote(str(e))}", status_code=302)
        except Exception:
            pass
        return RedirectResponse(
            f"/device/{device_id}/new?flash={quote(_('groups.import_fail'))}", status_code=302)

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
        return RedirectResponse(f"/device/{device_id}/new", status_code=302)

    try:
        result = await org_api.import_healthsite(token, facility, role=role,
                                                 admin_email=admin_email.strip())
        if result.get("added"):
            return _select_and_return(req, device_id, result.get("id", ""),
                                      _invite_flash(_, result, "groups.import_added"))
        return RedirectResponse(f"/device/{device_id}/new?flash={quote(_('groups.import_dup'))}", status_code=302)
    except httpx.HTTPStatusError as e:
        if e.response.status_code in (400, 409, 422):
            return RedirectResponse(f"/device/{device_id}/new?flash={quote(str(e))}", status_code=302)
    except Exception:
        pass
    return RedirectResponse(f"/device/{device_id}/new?flash={quote(_('groups.import_fail'))}", status_code=302)


@rt("/device/{device_id}/new/create-healthsite")
async def post(req, device_id: str, name: str = "", type: str = "clinic", country: str = "",
               address: str = "", admin_email: str = "", creator_role: str = "admin",
               confirm_new: str = "", latitude: str = "", longitude: str = ""):
    token, redirect = auth_helper.require_auth(req)
    if redirect: return redirect

    lang = req.session.get("lang", "en")
    _ = make_t(lang)
    values = {"name": name, "type": type, "country": country, "address": address,
              "admin_email": admin_email, "creator_role": creator_role,
              "confirm_new": confirm_new == "1", "latitude": latitude, "longitude": longitude}
    result = await create_facility(token, _, values)
    if result["ok"]:
        return _select_and_return(req, device_id, result["org"].get("id", ""), result["flash"])

    form, orgs, redirect = await _form_and_orgs(req, token, lang, device_id)
    if redirect: return redirect
    return _build_page(req, lang, device_id, form, orgs, results=result["results"], query=name,
                       error=result["error"], open_hs=True, create_open=True,
                       create_values=values, create_confirm=result["confirm"])


@rt("/device/{device_id}/new")
async def post(req, device_id: str):
    token, redirect =  auth_helper.require_auth(req)
    if redirect: return redirect

    lang = req.session.get("lang", "en")
    _ = make_t(lang)

    # Reject a malformed UID before building a payload: the API would answer
    # with a bare 422 and the catch-all below would silently re-render the
    # wizard with the user's input lost.
    if not _valid_uid(device_id):
        return _uid_error_redirect(lang, device_id)

    form = await req.form()

    def field(name: str) -> str:
        v = form.get(name)
        return "" if v is None else str(v)

    name = field("name").strip()
    if not name:
        from features.devices.static.guides import GUIDES, CATEGORY_FALLBACKS
        cat_slug = field("category_id")
        cat_first = ""
        if cat_slug:
            guide = {g["slug"]: g for g in GUIDES}.get(cat_slug)
            title = (guide.get(lang) or guide).get("title") if guide else CATEGORY_FALLBACKS.get(cat_slug, {}).get(lang, "Other")
            cat_first = (title or "").split()[0]
        name = " ".join(x for x in [cat_first, field("manufacturer").strip(), field("model").strip()] if x)
    payload = {"name": name or _("new_device.name_unknown")}
    if device_id:         payload["id"]        = device_id
    if field("organization_id"): payload["organization_id"]  = field("organization_id")
    if field("healthsite_id"):   payload["healthsite_id"]    = field("healthsite_id")
    if field("organization_maintenance_id"):
        payload["organization_maintenance_id"] = field("organization_maintenance_id")
    if field("manufacturer"):    payload["manufacturer"]     = field("manufacturer")
    if field("model"):           payload["model"]            = field("model")
    if field("serial_number"):   payload["serial_number"]    = field("serial_number")
    if field("category_id"):     payload["category_id"]      = field("category_id")
    if field("location"):        payload["location"]         = field("location")
    if field("acquisition_type"):payload["acquisition_type"] = field("acquisition_type")
    if field("acquisition_date"):payload["acquisition_date"] = field("acquisition_date")
    if field("last_maintenance"):payload["last_maintenance"] = field("last_maintenance")
    if field("next_maintenance"):payload["next_maintenance"] = field("next_maintenance")
    if field("notes"):           payload["notes"]            = field("notes")

    def back_with_error(msg: str):
        # The wizard restores the typed values from sessionStorage, so only the
        # reason needs to travel back.
        return RedirectResponse(
            f"/device/{device_id}/new?flash={quote(msg)}", status_code=303)

    try:
        if field("manufacture_year"):
            payload["manufacture_year"] = int(field("manufacture_year"))
        if field("latitude"):
            payload["latitude"] = float(field("latitude"))
        if field("longitude"):
            payload["longitude"] = float(field("longitude"))
    except ValueError:
        return back_with_error(_("new_device.err_invalid_number"))

    try:
        await devices_api.create_device(token, payload)
    except httpx.HTTPStatusError as e:
        status = e.response.status_code
        if status == 401:
            auth_helper.clear_session(req)
            return RedirectResponse("/login?expired=1", status_code=302)
        if status == 403:
            key = ("new_device.err_no_org" if "No organization membership" in str(e)
                   else "new_device.err_not_member")
            return back_with_error(_(key))
        return back_with_error(_("new_device.err_failed").format(detail=str(e)))
    except Exception:
        return back_with_error(_("new_device.err_failed").format(detail=""))

    # The device exists from here on. Photo and documents are best effort: a
    # failure must not send the user back to a wizard for a device that is
    # already registered.
    photo = form.get("photo") or form.get("photo_camera")
    has_photo = bool(getattr(photo, "filename", ""))
    if photo is not None and has_photo:
        try:
            photo_data = await photo.read()
            if photo_data:
                await devices_api.upload_device_photo(
                    token, device_id,
                    photo.filename or "device_photo.jpg",
                    photo_data,
                    photo.content_type,
                )
        except Exception:
            pass
    attached_documents = 0
    try:
        attached_documents = await attach_selected(token, device_id, form.getlist("ifixit_doc"))
        attached_documents += await attach_library_selected(token, device_id, form.getlist("library_doc"))
    except Exception:
        pass
    upload_error = None
    doc_file = form.get("doc_file")
    if getattr(doc_file, "filename", ""):
        try:
            content = await doc_file.read()
            if content:
                title = (form.get("doc_title") or "").strip() or os.path.splitext(doc_file.filename)[0]
                await docs_api.upload(token, device_id, doc_file.filename, content, title,
                                      form.get("doc_type") or "general_guide",
                                      form.get("doc_language") or "en")
                attached_documents += 1
        except httpx.HTTPStatusError as e:
            upload_error = str(e) if e.response.status_code < 500 else ""
        except Exception:
            upload_error = ""
    if posthog_client is not None:
        try:
            posthog_client.capture(
                event="device_registered",
                properties={
                    "category_id": payload.get("category_id", ""),
                    "has_photo": has_photo,
                    "attached_documents": attached_documents,
                },
            )
        except Exception:
            pass
    # Consumed: don't carry this clinic into the next registration.
    req.session.pop("last_healthsite", None)
    if upload_error is not None:
        # The device is registered but the PDF was not: open its documents
        # section with the error so the user can try the upload again there.
        return RedirectResponse(
            f"/devices/{device_id}/edit?docs=error&docs_detail={quote(upload_error)}#documents",
            status_code=303)
    return RedirectResponse(f"/device/{device_id}", status_code=303)
