"""Search for a maintenance team: by name, or near the user's location.

`maintenance_picker` is the button plus dialog put next to a maintenance
organization <select> (device registration wizard, device page). Results come
from GET /maintenance-teams/search as an HTML fragment, so choosing a team
fills the select without reloading the page and the wizard keeps what was
typed.
"""

import httpx
from fasthtml.common import *
from starlette.responses import HTMLResponse

import features.auth.helper as auth_helper
import features.groups.api as org_api
from components import lucide, _js_json
from i18n import t as make_t

rt = APIRouter()

RADIUS_CHOICES = ("10", "50", "200")
DEFAULT_RADIUS = "50"
# FastHTML gives inputs a name from their id. Pointing them at a form that
# does not exist keeps the dialog's search fields out of the surrounding
# device form when it is submitted.
NO_FORM = "mt-no-form"


def maintenance_picker(_, select_id: str = "organization_maintenance_id",
                       storage_key: str = ""):
    """Open button, dialog and script. The dialog's search fields are kept out
    of any surrounding form (see NO_FORM).

    The select lists only the user's own teams; a team chosen here is added to
    it. `storage_key` (sessionStorage) remembers that team, so a page that
    reloads and restores its fields (the registration wizard) still has it."""
    texts = {
        "searching": _("maint_search.searching"),
        "no_geo": _("maint_search.no_geo"),
        "need_input": _("maint_search.need_input"),
        "error": _("maint_search.error"),
    }
    js = """
(function () {
    const SELECT_ID = @@SELECT_ID@@;
    const STORE = @@STORE@@;
    const T = @@TEXTS@@;
    const dlg = document.getElementById('mtDialog');
    const results = document.getElementById('mt-results');
    const nameEl = document.getElementById('mt-q');
    const radiusEl = document.getElementById('mt-radius');

    function message(text) {
        results.innerHTML = '';
        const p = document.createElement('p');
        p.className = 'fmt-msg';
        p.textContent = text;
        results.appendChild(p);
    }
    function run(params) {
        message(T.searching);
        fetch('/maintenance-teams/search?' + params.toString(), { credentials: 'same-origin' })
            .then(function (r) { if (!r.ok) throw new Error(); return r.text(); })
            .then(function (html) { results.innerHTML = html; })
            .catch(function () { message(T.error); });
    }
    window.mtSearchByName = function () {
        const q = nameEl.value.trim();
        if (!q) { message(T.need_input); nameEl.focus(); return; }
        run(new URLSearchParams({ q: q }));
    };
    window.mtSearchNear = function () {
        if (!navigator.geolocation) { message(T.no_geo); return; }
        message(T.searching);
        navigator.geolocation.getCurrentPosition(function (p) {
            const params = new URLSearchParams({
                lat: p.coords.latitude.toFixed(6),
                lng: p.coords.longitude.toFixed(6),
                radius_km: radiusEl.value,
            });
            // A typed name narrows the nearby teams.
            if (nameEl.value.trim()) params.set('q', nameEl.value.trim());
            run(params);
        }, function () { message(T.no_geo); }, { timeout: 15000 });
    };
    function addOption(id, name) {
        const sel = document.getElementById(SELECT_ID);
        if (!sel || !id) return sel;
        let found = false;
        Array.from(sel.options).forEach(function (o) { if (o.value === id) found = true; });
        if (!found) sel.add(new Option(name || id, id));
        return sel;
    }
    // A team chosen before a reload: put it back so the restored value exists.
    if (STORE) {
        try {
            const kept = JSON.parse(sessionStorage.getItem(STORE) || 'null');
            if (kept) addOption(kept.id, kept.name);
        } catch (e) {}
    }
    window.mtPick = function (btn) {
        const id = btn.dataset.id;
        const sel = addOption(id, btn.dataset.name);
        if (!sel) return;
        if (STORE) {
            try { sessionStorage.setItem(STORE, JSON.stringify({ id: id, name: btn.dataset.name })); } catch (e) {}
        }
        sel.value = id;
        // The wizard saves its fields on change.
        sel.dispatchEvent(new Event('change', { bubbles: true }));
        dlg.close();
    };
    // Enter in the name box searches instead of submitting the outer form.
    nameEl.addEventListener('keydown', function (e) {
        if (e.key === 'Enter') { e.preventDefault(); window.mtSearchByName(); }
    });
})();
"""
    js = (js.replace("@@SELECT_ID@@", _js_json(select_id))
            .replace("@@STORE@@", _js_json(storage_key))
            .replace("@@TEXTS@@", _js_json(texts)))

    open_btn = Button(lucide("search"), " ", _("maint_search.open_btn"), type="button",
                      cls="btn btn-secondary btn-sm", style="margin-top:8px;",
                      onclick="document.getElementById('mtDialog').showModal()")
    dialog = Dialog(
        H3(_("maint_search.title")),
        P(_("maint_search.desc"), cls="fmt-desc"),
        Div(Label(_("maint_search.name_label"), cls="label", for_="mt-q"),
            Div(Input(id="mt-q", type="search", cls="input", autocomplete="off", form=NO_FORM,
                      placeholder=_("maint_search.name_placeholder")),
                Button(lucide("search"), " ", _("maint_search.search_btn"), type="button",
                       cls="btn btn-primary btn-sm", onclick="mtSearchByName()"),
                cls="fmt-inline"),
            cls="fmt-section"),
        Div(Span(_("maint_search.near_label"), cls="fmt-section-title"),
            Div(Select(*[Option(f"{r} km", value=r, selected=(r == DEFAULT_RADIUS))
                         for r in RADIUS_CHOICES],
                       id="mt-radius", cls="input", form=NO_FORM,
                       aria_label=_("maint_search.radius_label")),
                Button(lucide("map-pin"), " ", _("maint_search.near_btn"), type="button",
                       cls="btn btn-secondary btn-sm", onclick="mtSearchNear()"),
                cls="fmt-inline"),
            cls="fmt-section"),
        Div(id="mt-results", cls="fmt-results", aria_live="polite"),
        P(_("maint_search.not_listed_hint"), cls="fmt-msg",
          style="margin-top:var(--space-4);font-size:0.8rem;"),
        Div(Button(_("maint_search.close_btn"), type="button", cls="btn btn-secondary btn-sm",
                   onclick="document.getElementById('mtDialog').close()"),
            cls="fmt-actions"),
        id="mtDialog", cls="fmt-dialog",
    )
    return open_btn, dialog, Script(js)


def _results(_, teams, near: bool, radius: str):
    if not teams:
        msg = (_("maint_search.none_near").format(km=radius) if near
               else _("maint_search.none_name"))
        return Div(Div(lucide("wrench"), cls="empty-ico"), P(msg, style="margin:0;"),
                   cls="empty", style="padding:var(--space-6) var(--space-4);")
    rows = []
    for team in teams:
        meta = [x for x in (team.get("region"), team.get("country")) if x]
        if team.get("distance_km") is not None:
            meta.append(_("maint_search.km_away").format(km=team["distance_km"]))
        rows.append(Div(
            Div(Div(team.get("name", ""), cls="fmt-row-name"),
                Div(" · ".join(meta), cls="fmt-row-meta") if meta else ""),
            Button(_("maint_search.choose_btn"), type="button", cls="btn btn-primary btn-sm",
                   data_id=team["id"], data_name=team.get("name", ""),
                   onclick="mtPick(this)"),
            cls="fmt-row",
        ))
    return Div(*rows, cls="fmt-results", style="margin-top:0;")


@rt("/maintenance-teams/search")
async def get(req, q: str = "", lat: str = "", lng: str = "", radius_km: str = DEFAULT_RADIUS):
    token, redirect = auth_helper.require_auth(req)
    if redirect:
        return redirect
    _ = make_t(req.session.get("lang", "en"))
    # A bare fragment: it is put inside the dialog, not shown as a page.
    return HTMLResponse(to_xml(await _search(_, token, q, lat, lng, radius_km)))


async def _search(_, token, q, lat, lng, radius_km):
    if radius_km not in RADIUS_CHOICES:
        radius_km = DEFAULT_RADIUS
    near = bool(lat and lng)
    try:
        teams = await org_api.search_maintenance_teams(
            token, q=q.strip(), lat=lat, lng=lng, radius_km=radius_km)
    except httpx.HTTPStatusError as e:
        if e.response.status_code == 400:
            return P(_("maint_search.need_input"), cls="fmt-msg")
        return P(_("maint_search.error"), cls="fmt-msg")
    except Exception:
        return P(_("maint_search.error"), cls="fmt-msg")
    return _results(_, teams, near, radius_km)
