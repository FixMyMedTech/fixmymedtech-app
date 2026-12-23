# pages.py — parts library, device type templates, a device's parts page and
# the "find a part" search.
#
#   /parts                         device types (generic templates) + search
#   /parts/types/{slug}            one type: flow diagram + generic BOM
#   /parts/classes                 the generic part library
#   /parts/find?q=&part_class=     harvestable parts in other devices
#   /device/{id}/parts             one device: type, flow diagram, specific BOM
#
# The API enforces who may edit (routers/parts.py); the page only hides the
# forms from people who can't.

from urllib.parse import quote

import httpx
from fasthtml.common import *
from starlette.responses import RedirectResponse

import features.auth.helper as auth_helper
import features.parts.api as parts_api
from components import page_shell, status_badge
from features.parts.components import (PARTS_CSS, SALVAGE_BADGE, flow_diagram, generic_bom_table,
                                       safety_note, short_name, subsystem_label)
from i18n import t as make_t

rt = APIRouter()

CONDITIONS = ("unknown", "working", "tested_ok", "faulty", "removed")
CONDITION_BADGE = {"working": "badge-green", "tested_ok": "badge-green", "faulty": "badge-red",
                   "removed": "badge-gray", "unknown": "badge-gray"}
SUBSYSTEMS = ("power", "control", "electronics", "ui", "sensing", "actuation", "fluidics",
              "pneumatics", "thermal", "optics", "mechanical", "structure", "consumables",
              "accessories")


def _expired(req, e: Exception):
    if isinstance(e, httpx.HTTPStatusError) and e.response.status_code == 401:
        auth_helper.clear_session(req)
        return RedirectResponse("/login?expired=1", status_code=302)
    return None


def _err(e: Exception) -> str:
    return str(e) if isinstance(e, httpx.HTTPStatusError) and e.response.status_code < 500 else ""


def _flash(_, req):
    if req.query_params.get("error"):
        msg = req.query_params["error"]
        return Div(_("parts.save_failed") if msg == "error" else msg, cls="alert alert-error",
                   style="margin-bottom:14px;")
    if req.query_params.get("ok"):
        return Div(_(f"parts.ok_{req.query_params['ok']}"), cls="alert alert-success",
                   style="margin-bottom:14px;")
    return ""


def _back(device_id: str, ok: str = "", error: str = "", anchor: str = "bom"):
    q = f"?ok={quote(ok)}" if ok else (f"?error={quote(error)}" if error else "")
    return RedirectResponse(f"/device/{device_id}/parts{q}#{anchor}", status_code=303)


# ── Library ──────────────────────────────────────────────────

def _search_form(_, classes: list, q: str = "", part_class: str = ""):
    return Form(
        Div(
            Div(Label(_("parts.find_q"), cls="label"),
                Input(name="q", value=q, cls="input", placeholder=_("parts.find_q_ph"))),
            Div(Label(_("parts.find_class"), cls="label"),
                Select(Option(_("parts.any_class"), value=""),
                       *[Option(c["name"], value=c["slug"], selected=(c["slug"] == part_class))
                         for c in sorted(classes, key=lambda c: c["name"].lower())],
                       name="part_class", cls="input")),
            Div(Button(_("parts.find_btn"), type="submit", cls="btn btn-primary"),
                style="display:flex;align-items:flex-end;"),
            style="display:grid;grid-template-columns:2fr 2fr auto;gap:10px;",
        ),
        method="get", action="/parts/find",
    )


@rt("/parts")
async def library(req):
    token, redirect = auth_helper.require_auth(req)
    if redirect: return redirect
    lang = req.session.get("lang", "en")
    _ = make_t(lang)
    try:
        types = await parts_api.get_types(token)
        classes = await parts_api.get_classes(token)
    except Exception as e:
        return _expired(req, e) or page_shell(Div(_("parts.load_failed"), cls="alert alert-error"),
                                              current="/parts", lang=lang)
    cards = [
        A(Div(t["name"], cls="type-name"),
          Div(f'{t["part_count"]} {_("parts.n_parts")} · {t["flow_count"]} {_("parts.n_flows")}'
              + (f' · {t["device_count"]} {_("parts.n_devices")}' if t.get("device_count") else ""),
              cls="type-meta"),
          href=f'/parts/types/{t["slug"]}', cls="card type-card")
        for t in types
    ]
    content = Div(
        Style(PARTS_CSS),
        Div(Div(H1(_("parts.title")), P(_("parts.intro"), style="color:var(--c-text-3);max-width:720px;")),
            A(_("parts.classes_link"), href="/parts/classes", cls="btn btn-secondary btn-sm"),
            cls="page-header", style="margin-bottom:16px;"),
        Div(H3(_("parts.find_title"), style="margin-bottom:10px;"), _search_form(_, classes),
            cls="card", style="margin-bottom:16px;"),
        H3(_("parts.types_title"), style="margin:8px 0 10px;"),
        Div(*cards, cls="type-grid") if cards else P(_("parts.no_types")),
    )
    return page_shell(content, current="/parts", lang=lang, title=f'{_("parts.title")} · FixMyMedTech')


@rt("/parts/types/{slug}")
async def type_page(req, slug: str):
    token, redirect = auth_helper.require_auth(req)
    if redirect: return redirect
    lang = req.session.get("lang", "en")
    _ = make_t(lang)
    try:
        dt = await parts_api.get_type(token, slug)
    except Exception as e:
        return _expired(req, e) or RedirectResponse("/parts", status_code=302)
    content = Div(
        Style(PARTS_CSS),
        A(_("parts.back_library"), href="/parts",
          style="font-size:.875rem;color:var(--c-text-3);text-decoration:none;display:inline-block;margin-bottom:14px;"),
        Div(Div(H1(dt["name"]),
                P(dt.get("ifixit_category") or "", cls="bom-meta")),
            cls="page-header", style="margin-bottom:16px;"),
        Div(H3(_("parts.diagram_title"), style="margin-bottom:6px;"),
            P(_("parts.diagram_help"), style="color:var(--c-text-3);font-size:.85rem;margin-bottom:12px;"),
            flow_diagram(_, dt), cls="card", style="margin-bottom:16px;"),
        Div(H3(_("parts.generic_title"), style="margin-bottom:6px;"),
            P(_("parts.generic_help"), style="color:var(--c-text-3);font-size:.85rem;margin-bottom:12px;"),
            generic_bom_table(_, dt), cls="card", style="margin-bottom:16px;"),
        safety_note(_),
    )
    return page_shell(content, current="/parts", lang=lang, title=f'{dt["name"]} · FixMyMedTech')


@rt("/parts/classes")
async def classes_page(req):
    token, redirect = auth_helper.require_auth(req)
    if redirect: return redirect
    lang = req.session.get("lang", "en")
    _ = make_t(lang)
    try:
        classes = await parts_api.get_classes(token)
    except Exception as e:
        return _expired(req, e) or RedirectResponse("/parts", status_code=302)
    rows, last = [], None
    for c in classes:
        if c["group"] != last:
            last = c["group"]
            rows.append(Tr(Td(subsystem_label(_, last), colspan="4", cls="bom-sub",
                              style="background:var(--c-bg-2);")))
        rows.append(Tr(
            Td(Div(c["name"], style="font-weight:500;color:var(--c-text);"), Div(c["slug"], cls="bom-meta")),
            Td(", ".join(c.get("specs") or []), style="font-size:.8rem;"),
            Td(Span(_(f'parts.salvage_{c["salvage_value"]}'),
                    cls=f'badge {SALVAGE_BADGE.get(c["salvage_value"], "badge-gray")}')),
            Td(c.get("safety") or "", style="font-size:.78rem;"),
        ))
    content = Div(
        Style(PARTS_CSS),
        A(_("parts.back_library"), href="/parts",
          style="font-size:.875rem;color:var(--c-text-3);text-decoration:none;display:inline-block;margin-bottom:14px;"),
        H1(_("parts.classes_title"), style="margin-bottom:6px;"),
        P(_("parts.classes_help"), style="color:var(--c-text-3);margin-bottom:16px;max-width:720px;"),
        Div(Table(Thead(Tr(Th(_("parts.col_part")), Th(_("parts.col_specs")), Th(_("parts.col_salvage")),
                           Th(_("parts.col_safety")))),
                  Tbody(*rows)), cls="table-wrap"),
    )
    return page_shell(content, current="/parts", lang=lang, title=f'{_("parts.classes_title")} · FixMyMedTech')


@rt("/parts/find")
async def find_page(req, q: str = "", part_class: str = ""):
    token, redirect = auth_helper.require_auth(req)
    if redirect: return redirect
    lang = req.session.get("lang", "en")
    _ = make_t(lang)
    try:
        classes = await parts_api.get_classes(token)
        results = await parts_api.find_parts(token, q, part_class) if (q or part_class) else []
    except Exception as e:
        return _expired(req, e) or RedirectResponse("/parts", status_code=302)
    items = []
    for r in results:
        d = r["device"]
        place = ", ".join(x for x in (d.get("region"), d.get("country")) if x)
        maint = d.get("maintained_by")
        items.append(Div(
            Div(Span(r["name"], cls="bom-name"),
                Span(_("parts.exact"), cls="badge badge-blue") if r.get("exact_match") else "",
                Span(_(f'parts.cond_{r["condition"]}'), cls=f'badge {CONDITION_BADGE.get(r["condition"], "badge-gray")}'),
                style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;"),
            Div(" · ".join(x for x in (r.get("manufacturer"), r.get("mpn"), r.get("oem_part_number"),
                                       r.get("specs")) if x), cls="bom-meta"),
            Div(
                f'{_("parts.in_device")}: ',
                A(" ".join(x for x in (d.get("manufacturer"), d.get("model")) if x) or d.get("name"),
                  href=f'/device/{d["id"]}/parts', style="color:var(--c-primary);"),
                " ", status_badge(d.get("status") or "operational", lang=lang),
                f" · {place}" if place else "",
                Span(" · ", _("parts.maintained_by"), " ",
                     A(maint["name"], href=f'/groups/{maint["id"]}/view', style="color:var(--c-primary);"))
                if maint else "",
                style="font-size:.84rem;margin-top:6px;color:var(--c-text-2);",
            ),
            cls="bom-item",
        ))
    content = Div(
        Style(PARTS_CSS),
        A(_("parts.back_library"), href="/parts",
          style="font-size:.875rem;color:var(--c-text-3);text-decoration:none;display:inline-block;margin-bottom:14px;"),
        H1(_("parts.find_title"), style="margin-bottom:6px;"),
        P(_("parts.find_help"), style="color:var(--c-text-3);margin-bottom:14px;max-width:720px;"),
        Div(_search_form(_, classes, q, part_class), cls="card", style="margin-bottom:16px;"),
        (Div(*items) if items else P(_("parts.find_none"), style="color:var(--c-text-3);"))
        if (q or part_class) else "",
    )
    return page_shell(content, current="/parts", lang=lang, title=f'{_("parts.find_title")} · FixMyMedTech')


# ── One device ───────────────────────────────────────────────

def _class_select(_, classes: list, selected: str = ""):
    return Select(Option(_("parts.no_class"), value=""),
                  *[Option(c["name"], value=c["slug"], selected=(c["slug"] == selected))
                    for c in sorted(classes, key=lambda c: c["name"].lower())],
                  name="part_class_slug", cls="input")


def _part_fields(_, classes: list, p: dict = None):
    p = p or {}
    return [
        Div(Label(_("parts.f_name"), cls="label"),
            Input(name="name", value=p.get("name") or "", cls="input", placeholder=_("parts.f_name_ph"))),
        Div(Label(_("parts.f_class"), cls="label"), _class_select(_, classes, p.get("part_class_slug") or "")),
        Div(Label(_("parts.f_subsystem"), cls="label"),
            Select(Option("", value=""),
                   *[Option(subsystem_label(_, s), value=s, selected=(s == p.get("subsystem"))) for s in SUBSYSTEMS],
                   name="subsystem", cls="input")),
        Div(Label(_("parts.f_manufacturer"), cls="label"),
            Input(name="manufacturer", value=p.get("manufacturer") or "", cls="input", placeholder="Mean Well")),
        Div(Label(_("parts.f_mpn"), cls="label"),
            Input(name="mpn", value=p.get("mpn") or "", cls="input", placeholder="LRS-150-24")),
        Div(Label(_("parts.f_oem"), cls="label"),
            Input(name="oem_part_number", value=p.get("oem_part_number") or "", cls="input")),
        Div(Label(_("parts.f_specs"), cls="label"),
            Input(name="specs", value=p.get("specs") or "", cls="input", placeholder=_("parts.f_specs_ph"))),
        Div(Label(_("parts.f_qty"), cls="label"),
            Input(name="quantity", type="number", min="1", value=str(p.get("quantity") or 1), cls="input")),
        Div(Label(_("parts.f_condition"), cls="label"),
            Select(*[Option(_(f"parts.cond_{c}"), value=c, selected=(c == (p.get("condition") or "unknown")))
                     for c in CONDITIONS], name="condition", cls="input")),
        Div(Label(Input(type="checkbox", name="harvestable", value="1", checked=bool(p.get("harvestable"))),
                  " ", _("parts.f_harvestable"), style="display:flex;gap:6px;align-items:center;font-size:.85rem;"),
            cls="wide"),
        Div(Label(_("parts.f_notes"), cls="label"),
            Textarea(p.get("notes") or "", name="notes", rows="2", cls="input"), cls="wide"),
    ]


def _part_item(_, device_id: str, p: dict, classes_by_slug: dict, classes: list, can_edit: bool):
    pc = classes_by_slug.get(p.get("part_class_slug") or "")
    meta = " · ".join(x for x in (p.get("manufacturer"), p.get("mpn"),
                                  f'OEM {p["oem_part_number"]}' if p.get("oem_part_number") else None,
                                  p.get("specs")) if x)
    summary = Summary(
        Span(p["name"], cls="bom-name"),
        Span(f'×{p["quantity"]}', cls="bom-meta") if (p.get("quantity") or 1) > 1 else "",
        Span(_(f'parts.cond_{p["condition"]}'), cls=f'badge {CONDITION_BADGE.get(p["condition"], "badge-gray")}'),
        Span(_("parts.harvestable"), cls="badge badge-blue") if p.get("harvestable") else "",
        Span(short_name(pc["name"]), cls="bom-meta") if pc and pc["name"] != p["name"] else "",
    )
    body = [Div(meta, cls="bom-meta", style="margin-top:6px;") if meta else "",
            P(p["notes"], style="font-size:.82rem;margin-top:6px;") if p.get("notes") else ""]
    if pc and pc.get("specs") and not p.get("specs"):
        body.append(Div(f'{_("parts.record_specs")}: {", ".join(pc["specs"])}', cls="bom-meta",
                        style="margin-top:6px;"))
    if can_edit:
        body.append(Form(*_part_fields(_, classes, p),
                         Div(Button(_("parts.save"), type="submit", cls="btn btn-primary btn-sm"), cls="wide"),
                         method="post", action=f'/device/{device_id}/parts/{p["id"]}/edit', cls="bom-form"))
        body.append(Form(Button(_("parts.delete"), type="submit", cls="btn btn-danger btn-sm"),
                         method="post", action=f'/device/{device_id}/parts/{p["id"]}/delete',
                         style="margin-top:8px;"))
    return Details(summary, *body, cls="bom-item")


@rt("/device/{device_id}/parts")
async def device_parts(req, device_id: str):
    token, redirect = auth_helper.require_auth(req)
    if redirect: return redirect
    lang = req.session.get("lang", "en")
    _ = make_t(lang)
    try:
        data = await parts_api.get_device_parts(token, device_id)
        types = await parts_api.get_types(token)
        classes = await parts_api.get_classes(token)
    except Exception as e:
        return _expired(req, e) or RedirectResponse(f"/device/{device_id}", status_code=302)

    d = data["device"]
    dt = data.get("device_type")
    parts = data.get("parts", [])
    can_edit = data.get("can_edit")
    classes_by_slug = {c["slug"]: c for c in classes}

    type_card = Div(
        H3(_("parts.type_title"), style="margin-bottom:6px;"),
        P(_("parts.type_help"), style="color:var(--c-text-3);font-size:.85rem;margin-bottom:10px;"),
        Form(
            Select(Option(_("parts.type_none"), value=""),
                   *[Option(t["name"], value=t["slug"], selected=(t["slug"] == d.get("device_type_slug")))
                     for t in types],
                   name="slug", cls="input", style="max-width:320px;"),
            Button(_("parts.save"), type="submit", cls="btn btn-primary btn-sm"),
            method="post", action=f"/device/{device_id}/parts/type",
            style="display:flex;gap:10px;align-items:center;flex-wrap:wrap;",
        ) if can_edit else P(dt["name"] if dt else _("parts.type_none"), style="font-weight:600;"),
        A(_("parts.open_template"), href=f'/parts/types/{dt["slug"]}',
          style="font-size:.82rem;color:var(--c-primary);display:inline-block;margin-top:8px;") if dt else "",
        cls="card", style="margin-bottom:16px;",
    )

    groups = {}
    for p in parts:
        groups.setdefault(p.get("subsystem") or "other", []).append(p)
    bom_items = []
    for sub, items in groups.items():
        bom_items.append(Div(subsystem_label(_, sub), cls="bom-sub"))
        bom_items += [_part_item(_, device_id, p, classes_by_slug, classes, can_edit) for p in items]

    bom_card = Div(
        Div(H3(_("parts.specific_title")),
            Form(Button(_("parts.from_template"), type="submit", cls="btn btn-secondary btn-sm"),
                 method="post", action=f"/device/{device_id}/parts/template")
            if (can_edit and dt) else "",
            style="display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap;margin-bottom:6px;"),
        P(_("parts.specific_help"), style="color:var(--c-text-3);font-size:.85rem;margin-bottom:12px;"),
        *(bom_items or [P(_("parts.specific_none"), style="color:var(--c-text-3);font-size:.85rem;")]),
        Details(
            Summary(_("parts.add_title"), cls="btn btn-primary btn-sm", style="display:inline-block;"),
            Form(*_part_fields(_, classes),
                 Div(Button(_("parts.add_btn"), type="submit", cls="btn btn-primary"), cls="wide"),
                 method="post", action=f"/device/{device_id}/parts/add", cls="bom-form"),
            style="margin-top:12px;",
        ) if can_edit else "",
        id="bom", cls="card", style="margin-bottom:16px;",
    )

    content = Div(
        Style(PARTS_CSS),
        A(_("parts.back_device"), href=f"/device/{device_id}",
          style="font-size:.875rem;color:var(--c-text-3);text-decoration:none;display:inline-block;margin-bottom:14px;"),
        Div(Div(H1(f'{_("parts.device_title")}: {d["name"]}'),
                P(" ".join(x for x in (d.get("manufacturer"), d.get("model")) if x), style="color:var(--c-text-3);")),
            status_badge(d.get("status") or "operational", lang=lang),
            cls="page-header", style="margin-bottom:16px;"),
        _flash(_, req),
        type_card,
        Div(H3(_("parts.diagram_title"), style="margin-bottom:6px;"),
            P(_("parts.diagram_help"), style="color:var(--c-text-3);font-size:.85rem;margin-bottom:12px;"),
            flow_diagram(_, dt), id="diagram", cls="card", style="margin-bottom:16px;") if dt else "",
        bom_card,
        Details(Summary(_("parts.generic_title"), style="cursor:pointer;font-weight:600;"),
                P(_("parts.generic_help"), style="color:var(--c-text-3);font-size:.85rem;margin:8px 0 12px;"),
                generic_bom_table(_, dt), cls="card", style="margin-bottom:16px;") if dt else "",
        safety_note(_),
    )
    return page_shell(content, current="/devices", lang=lang,
                      title=f'{_("parts.device_title")}: {d["name"]} · FixMyMedTech')


def _form_data(form) -> dict:
    data = {k: (form.get(k) or "").strip() for k in
            ("name", "part_class_slug", "subsystem", "manufacturer", "mpn", "oem_part_number", "specs",
             "condition", "notes")}
    try:
        data["quantity"] = max(1, int(form.get("quantity") or 1))
    except ValueError:
        data["quantity"] = 1
    data["harvestable"] = form.get("harvestable") == "1"
    return data


@rt("/device/{device_id}/parts/type", methods=["post"])
async def post_type(req, device_id: str):
    token, redirect = auth_helper.require_auth(req)
    if redirect: return redirect
    form = await req.form()
    try:
        await parts_api.set_device_type(token, device_id, (form.get("slug") or "").strip())
    except Exception as e:
        return _expired(req, e) or _back(device_id, error=_err(e) or "error", anchor="")
    return _back(device_id, ok="type", anchor="")


@rt("/device/{device_id}/parts/template", methods=["post"])
async def post_template(req, device_id: str):
    token, redirect = auth_helper.require_auth(req)
    if redirect: return redirect
    try:
        await parts_api.add_from_template(token, device_id)
    except Exception as e:
        return _expired(req, e) or _back(device_id, error=_err(e) or "error")
    return _back(device_id, ok="template")


@rt("/device/{device_id}/parts/add", methods=["post"])
async def post_add(req, device_id: str):
    token, redirect = auth_helper.require_auth(req)
    if redirect: return redirect
    data = _form_data(await req.form())
    try:
        await parts_api.add_part(token, device_id, data)
    except Exception as e:
        return _expired(req, e) or _back(device_id, error=_err(e) or "error")
    return _back(device_id, ok="added")


@rt("/device/{device_id}/parts/{part_id}/edit", methods=["post"])
async def post_edit(req, device_id: str, part_id: str):
    token, redirect = auth_helper.require_auth(req)
    if redirect: return redirect
    data = _form_data(await req.form())
    try:
        await parts_api.update_part(token, device_id, part_id, data)
    except Exception as e:
        return _expired(req, e) or _back(device_id, error=_err(e) or "error")
    return _back(device_id, ok="saved")


@rt("/device/{device_id}/parts/{part_id}/delete", methods=["post"])
async def post_delete(req, device_id: str, part_id: str):
    token, redirect = auth_helper.require_auth(req)
    if redirect: return redirect
    try:
        await parts_api.delete_part(token, device_id, part_id)
    except Exception as e:
        return _expired(req, e) or _back(device_id, error=_err(e) or "error")
    return _back(device_id, ok="deleted")
