# ui.py — the phone-first pages.
#
#   /                    start a session, recent sessions, iFixit account (workspace key)
#   /s/{token}           one session: guided steps, parts, flow diagram, manuals
# The session link is enough to work on that session, so a connected platform
# can send its engineers straight in.
from urllib.parse import quote

from fasthtml.common import *
from sqlalchemy import select
from starlette.concurrency import run_in_threadpool
from starlette.responses import FileResponse, RedirectResponse, Response

from app import auth, bom, config, ifixit, manuals, service, vision
from app.db import (DeviceModel, Detection, Manual, Session, TeardownSession, Workspace)
from app.diagram import FLOW_CSS, flow_diagram
from app.i18n import LANGS, t
from app.library import CLASSES, TYPES, class_name
from app.workflow import PURPOSES, steps_for

CSS = """
:root { --c-primary:#0f766e; --c-bg:#f8fafc; --c-surface:#fff; --c-border:#e2e8f0; --c-text:#0f172a;
  --c-text-2:#334155; --c-text-3:#64748b; --c-amber-lt:#fef3c7; --r-md:8px; --font-mono:ui-monospace,monospace; }
* { box-sizing:border-box; }
body { margin:0; font-family:system-ui,sans-serif; background:var(--c-bg); color:var(--c-text); line-height:1.45; }
header { display:flex; justify-content:space-between; align-items:center; gap:8px; padding:12px 16px; background:var(--c-surface); border-bottom:1px solid var(--c-border); }
header b { font-size:1rem; } header small { color:var(--c-text-3); display:block; }
header a, a { color:var(--c-primary); }
main { max-width:760px; margin:0 auto; padding:16px; }
h1 { font-size:1.3rem; margin:0 0 4px; } h2 { font-size:1.05rem; margin:0 0 8px; } h3 { font-size:.75rem; text-transform:uppercase; color:var(--c-text-3); margin:18px 0 6px; }
.card { background:var(--c-surface); border:1px solid var(--c-border); border-radius:12px; padding:16px; margin-bottom:14px; }
.muted { color:var(--c-text-3); font-size:.85rem; }
label { display:block; font-size:.82rem; color:var(--c-text-2); margin:10px 0 4px; }
label.check { display:flex; gap:8px; align-items:flex-start; }
input:not([type=checkbox]), select, textarea { width:100%; padding:11px; font:inherit; border:1px solid var(--c-border); border-radius:var(--r-md); background:#fff; color:inherit; }
button, .btn { display:inline-block; font:inherit; font-weight:600; padding:11px 16px; border-radius:var(--r-md); border:1px solid var(--c-border); background:#fff; color:var(--c-text); cursor:pointer; text-decoration:none; }
button.primary, .btn.primary { background:var(--c-primary); border-color:var(--c-primary); color:#fff; }
.row { display:flex; gap:8px; flex-wrap:wrap; align-items:center; margin-top:12px; }
.row form { margin:0; }
nav.tabs { display:flex; gap:4px; overflow-x:auto; margin-bottom:14px; }
nav.tabs a { padding:8px 12px; border-radius:var(--r-md); text-decoration:none; color:var(--c-text-2); white-space:nowrap; }
nav.tabs a.on { background:var(--c-primary); color:#fff; }
.bar { height:8px; background:var(--c-border); border-radius:9px; overflow:hidden; margin-top:6px; }
.bar i { display:block; height:100%; background:var(--c-primary); }
.badge { display:inline-block; font-size:.7rem; font-weight:700; padding:2px 8px; border-radius:99px; background:#e2e8f0; color:#334155; }
.st_confirmed { background:#dcfce7; color:#166534; } .st_manual { background:#dbeafe; color:#1e40af; }
.st_suggested, .st_generic { background:var(--c-amber-lt); color:#92400e; } .st_absent { background:#f1f5f9; color:#94a3b8; }
.part { background:var(--c-surface); border:1px solid var(--c-border); border-radius:12px; padding:12px; margin-bottom:8px; }
.part.generic { border-style:dashed; }
.part summary { cursor:pointer; color:var(--c-primary); font-size:.85rem; margin-top:8px; }
.mono { font-family:var(--font-mono); font-size:.8rem; color:var(--c-text-3); }
.alert { background:var(--c-amber-lt); border-radius:var(--r-md); padding:10px 12px; margin-bottom:12px; }
.photo { position:relative; margin:10px 0; } .photo img { display:block; width:100%; border-radius:var(--r-md); }
.box { position:absolute; border:2px solid #f59e0b; border-radius:4px; } .box b { position:absolute; top:0; left:0; background:#f59e0b; color:#000; font-size:.7rem; padding:0 5px; }
.thumbs { display:grid; grid-template-columns:repeat(4,1fr); gap:6px; } .thumbs img { width:100%; aspect-ratio:1; object-fit:cover; border-radius:6px; }
""" + FLOW_CSS


app = FastHTML(pico=False, secret_key=config.SECRET,
               hdrs=(Meta(name="viewport", content="width=device-width, initial-scale=1"), Style(CSS)))
rt = app.route


def _lang(req, s=None) -> str:
    return req.session.get("lang") or (s.lang if s else None) or "en"


def page(req, lang, *content, title=None):
    _ = t(lang)
    here = req.url.path
    return (Title(title or _("app")),
            Header(Div(B(_("app")), Small(_("by"))),
                   Div(*[A(c.upper(), href=f"/lang/{c}?next={quote(here)}", style="margin-left:10px;"
                           + ("font-weight:700;" if c == lang else "")) for c in LANGS])),
            Main(*content))


@rt("/lang/{code}")
def set_lang(req, code: str, next: str = "/"):
    if code in LANGS:
        req.session["lang"] = code
    return RedirectResponse(next if next.startswith("/") and not next.startswith("//") else "/", status_code=303)


def _ws(req, db):
    wid = req.session.get("ws")
    return db.get(Workspace, wid) if wid else None


# ── Start ────────────────────────────────────────────────────

def _login(req, lang, error=""):
    _ = t(lang)
    return page(req, lang,
        Div(error, cls="alert") if error else "",
        Form(H1(_("login_title")), P(_("login_help"), cls="muted"),
             Label(_("key")), Input(name="key", type="password", required=True, autocomplete="current-password"),
             Div(Button(_("connect"), cls="primary"), cls="row"), method="post", action="/login", cls="card"),
        Form(H2(_("new_workspace")), Label(_("workspace_name")), Input(name="name", required=True, maxlength="80"),
             Div(Button(_("create")), cls="row"), method="post", action="/signup", cls="card")
        if config.SIGNUP_OPEN else "")


@rt("/login", methods=["post"])
async def post_login(req):
    form = await req.form()
    with Session() as db:
        ws = auth.workspace_for_key(db, form.get("key", ""))
    lang = _lang(req)
    if not ws:
        return _login(req, lang, t(lang)("bad_key"))
    req.session["ws"] = ws.id
    return RedirectResponse("/", status_code=303)


@rt("/signup", methods=["post"])
async def post_signup(req):
    if not config.SIGNUP_OPEN:
        return Response(status_code=404)
    name = (await req.form()).get("name", "").strip()[:80]
    if not name:
        return RedirectResponse("/", status_code=303)
    with Session() as db:
        ws, key = auth.create_workspace(db, name)
    req.session["ws"] = ws.id
    _ = t(_lang(req))
    return page(req, _lang(req), Div(P(_("key_once")), Input(value=key, readonly=True),
                                     Div(A(_("continue"), href="/", cls="btn primary"), cls="row"), cls="card"))


@rt("/logout", methods=["post"])
def post_logout(req):
    req.session.pop("ws", None)
    return RedirectResponse("/", status_code=303)


@rt("/")
def home(req):
    lang = _lang(req)
    _ = t(lang)
    with Session() as db:
        ws = _ws(req, db)
        if not ws:
            return _login(req, lang)
        recent = db.execute(select(TeardownSession, DeviceModel).join(DeviceModel, isouter=True)
                            .where(TeardownSession.workspace_id == ws.id)
                            .order_by(TeardownSession.created_at.desc()).limit(10)).all()
    return page(req, lang,
        Div(req.query_params["error"], cls="alert") if req.query_params.get("error") else "",
        Form(H1(_("start_title")),
             Label(_("brand")), Input(name="brand", maxlength="80"),
             Label(_("model")), Input(name="model", maxlength="80"),
             Label(_("type")), Select(Option(_("type_auto"), value=""),
                                      *[Option(v["name"], value=k) for k, v in
                                        sorted(TYPES.items(), key=lambda kv: kv[1]["name"])], name="type_slug"),
             P(_("brand_hint"), cls="muted"),
             Label(_("purpose")), Select(*[Option(_(f"p_{p}"), value=p) for p in PURPOSES], name="purpose"),
             Label(_("engineer")), Input(name="engineer", maxlength="80", value=req.session.get("engineer", "")),
             Div(Button(_("start"), cls="primary"), cls="row"), method="post", action="/start", cls="card"),
        Div(H2(_("recent")), *[P(A(f"{m.brand} {m.model}" if m else TYPES[s.type_slug]["name"], href=f"/s/{s.token}"),
                                 Span(f" · {_('p_' + s.purpose)} · {s.created_at:%Y-%m-%d}", cls="muted"))
                               for s, m in recent], cls="card") if recent else "",
        Form(H2(_("ifixit_title")), P(_("ifixit_help"), cls="muted"),
             P(_("ifixit_set"), cls="muted") if ws.ifixit_key_enc else "",
             Label(_("ifixit_key")), Input(name="ifixit_key", type="password", autocomplete="off"),
             Div(Button(_("save")), cls="row"), method="post", action="/settings", cls="card"),
        Form(Button(_("logout")), method="post", action="/logout"))


@rt("/start", methods=["post"])
async def post_start(req):
    f = await req.form()
    lang = _lang(req)
    req.session["engineer"] = f.get("engineer", "")
    with Session() as db:
        ws = _ws(req, db)
        if not ws:
            return RedirectResponse("/", status_code=303)
        try:
            s = service.create_session(db, ws, type_slug=f.get("type_slug") or None, brand=f.get("brand"),
                                       model=f.get("model"), purpose=f.get("purpose"), engineer=f.get("engineer"),
                                       lang=lang)
        except service.Problem:
            return RedirectResponse(f"/?error={quote(t(lang)('type'))}", status_code=303)
    return RedirectResponse(f"/s/{s.token}", status_code=303)


@rt("/settings", methods=["post"])
async def post_settings(req):
    key = (await req.form()).get("ifixit_key", "").strip()
    with Session() as db:
        ws = _ws(req, db)
        if ws:
            ws.ifixit_key_enc = auth.encrypt(key) if key else None
            db.commit()
    return RedirectResponse("/", status_code=303)


# ── One session ──────────────────────────────────────────────

def _progress(_, data):
    pct = round(100 * data["confirmed"] / data["total"]) if data["total"] else 0
    return Div(Div(_("confirmed_of", c=data["confirmed"], t=data["total"]), cls="muted"),
               Div(I(style=f"width:{pct}%"), cls="bar"), style="margin:8px 0 14px;")


def _shell(req, db, s, tab, *content):
    lang = _lang(req, s)
    _ = t(lang)
    m = db.get(DeviceModel, s.model_id) if s.model_id else None
    data = bom.build(db, s.type_slug, model_id=s.model_id, session_id=s.id)
    error = req.query_params.get("error")
    ok = req.query_params.get("ok")
    return page(req, lang,
        P(A("← " + _("back_platform"), href=s.return_url)) if s.return_url else "",
        H1(f"{m.brand} {m.model}" if m else TYPES[s.type_slug]["name"]),
        Div(f"{TYPES[s.type_slug]['name']} · {_('p_' + s.purpose)}", cls="muted"),
        _progress(_, data),
        Nav(*[A(_(label), href=f"/s/{s.token}?tab={key}", cls="on" if key == tab else "")
              for key, label in (("guide", "guide"), ("parts", "parts"), ("flows", "flows"), ("manuals", "manuals"))],
            cls="tabs"),
        Div(_("need_photo") if error == "need_photo" else f'{_("failed")}: {error}', cls="alert") if error else "",
        Div(_("manual_done", n=ok), cls="alert") if ok else "",
        *content,
        title=f"{m.brand} {m.model}" if m else None)


def _load(req, db, token):
    return service.session_by_token(db, token)


def _gone():
    return Response("This session link is unknown or has expired.", status_code=404)


def _go(s, tab="guide", step=None, error=None, ok=None, anchor=""):
    q = f"?tab={tab}" + (f"&step={step}" if step else "") + (f"&error={quote(str(error)[:200])}" if error else "")
    q += f"&ok={ok}" if ok is not None else ""
    return RedirectResponse(f"/s/{s.token}{q}" + (f"#{anchor}" if anchor else ""), status_code=303)


def _photo_block(_, db, s, photo, step):
    found = db.scalars(select(Detection).where(Detection.photo_id == photo.id)).all()
    pending = [d for d in found if d.status == "pending"]
    return Div(
        Div(Img(src=f"/s/{s.token}/photo/{photo.id}"),
            *[Div(B(str(i + 1)), cls="box",
                  style=f"left:{d.x*100:.1f}%;top:{d.y*100:.1f}%;width:{d.w*100:.1f}%;height:{d.h*100:.1f}%")
              for i, d in enumerate(pending)], cls="photo"),
        Form(Button(_("identify")), Input(type="hidden", name="photo_id", value=photo.id),
             Input(type="hidden", name="step", value=step),
             P(_("identify_help"), cls="muted"), method="post", action=f"/s/{s.token}/identify")
        if vision.enabled() and step in ("open", "boards", "parts") else "",
        Div(H3(_("found_n")), *[
            Div(Form(B(f"{i + 1}. "), Span(d.text or "", cls="mono"),
                     Span(f" {d.confidence:.0%}" if isinstance(d.confidence, (int, float)) else "", cls="muted"),
                     Select(Option(_("class"), value=""),
                            *[Option(c["name"], value=k, selected=(k == d.class_slug))
                              for k, c in sorted(CLASSES.items(), key=lambda kv: kv[1]["name"])], name="class_slug"),
                     Input(type="hidden", name="step", value=step),
                     Div(Button(_("accept"), name="accept", value="1", cls="primary"),
                         Button(_("reject"), name="accept", value="0"), cls="row"),
                     method="post", action=f"/s/{s.token}/detection/{d.id}"), cls="part")
            for i, d in enumerate(pending)]) if pending else "",
    )


def _guide(req, db, s, step_key):
    _ = t(_lang(req, s))
    steps = steps_for(s.purpose)
    done = service.steps_done(db, s)
    keys = [k for k, _p, _s in steps]
    if step_key not in keys:
        step_key = next((k for k in keys if k not in done), None)
    if step_key is None:
        return [Div(P(_("finished")), A(_("export"), href=f"/s/{s.token}/export", cls="btn primary"), cls="card"),
                _step_list(_, s, keys, done, None)]
    needs_photo, share_default = next((p, sh) for k, p, sh in steps if k == step_key)
    tips = service.tips(db, s, step_key)
    mine = service.photos_of(db, s, step_key)
    if step_key == "parts":   # confirm against the inside photos
        mine = service.photos_of(db, s, "open") + service.photos_of(db, s, "boards")
    row = done.get(step_key)
    extra = []
    if step_key == "parts":
        extra = [_parts_list(_, db, s, "guide")]
    if step_key == "diagnose":
        extra = [Div(P(_("diagram_generic"), cls="muted"), flow_diagram(_, s.type_slug), cls="card")]
    return [
        Div(Div(_("step_of", n=keys.index(step_key) + 1, total=len(keys)), cls="muted"),
            H2(_(f"s_{step_key}")), P(_(f"h_{step_key}")),
            Div(H3(_("others_said")), Ul(*[Li(n) for n in tips["notes"]])) if tips["notes"] else "",
            Div(H3(_("others_photos")), Div(*[A(Img(src=f"/s/{s.token}/photo/{p.id}", loading="lazy"),
                                                href=f"/s/{s.token}/photo/{p.id}", target="_blank")
                                              for p in tips["photos"]], cls="thumbs")) if tips["photos"] else "",
            *[_photo_block(_, db, s, p, step_key) for p in mine],
            Form(Input(type="hidden", name="step", value=step_key),
                 Label(_("add_photo")),
                 Input(type="file", name="photo", accept="image/*", capture="environment", required=True),
                 Label(Input(type="checkbox", name="shared", value="1", checked=share_default), _("share"), cls="check"),
                 Div(Button(_("upload")), cls="row"),
                 method="post", action=f"/s/{s.token}/photo", enctype="multipart/form-data")
            if step_key != "parts" else "",
            cls="card"),
        *extra,
        Form(Input(type="hidden", name="step", value=step_key),
             Label(_("note")), Textarea(row.note if row and row.note else "", name="note", rows="3", maxlength="2000"),
             Label(Input(type="checkbox", name="share_note", value="1", checked=True), _("share_note"), cls="check"),
             (Label(_("skip_reason")), Input(name="skipped_reason", maxlength="200")) if needs_photo else "",
             Div(Button(_("done_next"), cls="primary"), cls="row"),
             method="post", action=f"/s/{s.token}/step", cls="card"),
        _step_list(_, s, keys, done, step_key),
    ]


def _step_list(_, s, keys, done, current):
    return Div(*[P(A(("✓ " if k in done else "○ ") + _(f"s_{k}"), href=f"/s/{s.token}?tab=guide&step={k}",
                     style="font-weight:700;" if k == current else "")) for k in keys], cls="card")


def _why(_, s, line):
    w = line["why"]
    rows = []
    if w["manual_pages"]:
        rows.append(P(_("why_manual"), Ul(*[Li(A(m["manual"], href=m["url"], target="_blank") if m["url"] else m["manual"],
                                                f", {_('page')} {m['page']}" if m["page"] else "")
                                           for m in w["manual_pages"]])))
    if w["in_type_template"]:
        rows.append(P(_("why_template")))
        if w["template_sources"]:
            rows.append(P(_("why_source"), Ul(*[Li(A(x["manual"], href=x["url"], target="_blank"),
                                                   f", {_('page')} {x['page']}" if x.get("page") else "")
                                               for x in w["template_sources"]])))
        else:
            rows.append(P(_("why_nosource")))
    seen, opened = w["found_in_opened_models"]
    if opened:
        rows.append(P(_("why_freq", a=seen, b=opened)))
    if w["confirmed_by_workspaces"]:
        rows.append(P(_("why_confirmed", n=w["confirmed_by_workspaces"])))
    return Details(Summary(_("why")), Div(*rows, cls="muted"))


def _part_card(_, s, line, tab, photos):
    hidden = [Input(type="hidden", name="tab", value=tab),
              Input(type="hidden", name="part_id", value=line["part_id"] or ""),
              Input(type="hidden", name="class_slug", value=line["class"] or "")]
    action = f"/s/{s.token}/part"
    meta = " · ".join(x for x in (line["manufacturer"], line["mpn"], line["oem_part_number"], line["specs"]) if x)
    anchor = f"p-{line['part_id'] or line['class']}"
    return Div(
        Div(B(line["name"]), " ", Span(_("st_" + line["status"]), cls=f"badge st_{line['status']}")),
        Div(line["role"] or "", cls="muted") if line["role"] else "",
        Div(meta, cls="mono") if meta else "",
        Form(*hidden, Button(_("present"), name="verdict", value="present", cls="primary"),
             Button(_("absent"), name="verdict", value="absent"), method="post", action=action, cls="row"),
        Details(Summary(_("details")),
            Form(*hidden, Input(type="hidden", name="verdict", value="present"),
                 Label(_("manufacturer")), Input(name="manufacturer", value=line["manufacturer"] or ""),
                 Label(_("mpn")), Input(name="mpn", value=line["mpn"] or "", autocapitalize="characters"),
                 Label(_("specs")), Input(name="specs", value=line["specs"] or ""),
                 Div(f"{_('record')}: {', '.join(line['record'])}", cls="muted") if line["record"] else "",
                 Label(_("quantity")), Input(name="quantity", type="number", min="1",
                                             value=line["quantity"] if isinstance(line["quantity"], int) else ""),
                 Label(_("photo_shows")), Select(Option(_("none"), value=""),
                        *[Option(f"#{i + 1}", value=p.id) for i, p in enumerate(photos)], name="photo_id"),
                 Label(Input(type="checkbox", name="harvestable", value="1", checked=line["harvestable"]),
                       _("harvestable"), cls="check"),
                 Input(type="hidden", name="has_details", value="1"),
                 Div(line["safety"], cls="alert") if line["safety"] else "",
                 Div(Button(_("save"), cls="primary"), cls="row"), method="post", action=action)),
        _why(_, s, line),
        cls="part" + (" generic" if line["status"] == "generic" else ""), id=anchor)


def _parts_list(_, db, s, tab):
    data = bom.build(db, s.type_slug, model_id=s.model_id, session_id=s.id)
    photos = service.photos_of(db, s)
    out, last = [], None
    for line in data["lines"]:
        if line["family"] != last:
            last = line["family"]
            out.append(H3(_(f"family_{last}")))
        out.append(_part_card(_, s, line, tab, photos))
    out.append(Details(Summary(_("add_part"), cls="btn"),
        Form(Input(type="hidden", name="tab", value=tab), Input(type="hidden", name="verdict", value="present"),
             Label(_("name")), Input(name="name"),
             Label(_("class")), Select(Option("", value=""), *[Option(c["name"], value=k) for k, c in
                    sorted(CLASSES.items(), key=lambda kv: kv[1]["name"])], name="class_slug"),
             Label(_("mpn")), Input(name="mpn"),
             Div(Button(_("save"), cls="primary"), cls="row"), method="post", action=f"/s/{s.token}/part", cls="card")))
    return Div(*out)


def _manuals(req, db, s):
    _ = t(_lang(req, s))
    if not s.model_id:
        return [Div(P(_("manual_need_model")), cls="card")]
    ws = db.get(Workspace, s.workspace_id)
    m = db.get(DeviceModel, s.model_id)
    listed = db.scalars(select(Manual).where(Manual.model_id == s.model_id).order_by(Manual.created_at)).all()
    docs, search_note = [], ""
    if req.query_params.get("ifixit"):
        key = auth.decrypt(ws.ifixit_key_enc)
        if not key:
            search_note = _("ifixit_need")
        else:
            try:
                docs = ifixit.search_documents(key, m.brand, m.model)
                search_note = "" if docs else _("ifixit_none")
            except Exception as e:
                search_note = f"{_('failed')}: {e.__class__.__name__}"
    return [
        Div(P(_("manual_help")), *[P(A(x.title, href=x.url, target="_blank") if x.url else x.title,
                                     Span(f" · {x.extracted_count}", cls="muted")) for x in listed], cls="card"),
        Div(A(_("ifixit_search"), href=f"/s/{s.token}?tab=manuals&ifixit=1", cls="btn"),
            P(search_note, cls="muted") if search_note else "",
            *[Form(P(A(d["title"], href=d["url"], target="_blank"), Span(f" · {d['page']}", cls="muted")),
                   Input(type="hidden", name="url", value=d["url"]), Input(type="hidden", name="title", value=d["title"]),
                   Button(_("manual_extract")) if manuals.enabled() else "",
                   method="post", action=f"/s/{s.token}/manual") for d in docs],
            P(_("ifixit_attr"), cls="muted") if docs else "", cls="card"),
        Form(H2(_("manual_upload")), Label(_("manual_title")), Input(name="title", required=True),
             Input(type="file", name="pdf", accept="application/pdf", required=True),
             Div(Button(_("manual_extract"), cls="primary"), cls="row"),
             method="post", action=f"/s/{s.token}/manual", enctype="multipart/form-data", cls="card")
        if manuals.enabled() else Div(P(_("manual_off"), cls="muted"), cls="card"),
    ]


@rt("/s/{token}")
def session_page(req, token: str, tab: str = "guide", step: str = ""):
    with Session() as db:
        s = _load(req, db, token)
        if not s:
            return _gone()
        _ = t(_lang(req, s))
        if tab == "parts":
            content = [_parts_list(_, db, s, "parts")]
        elif tab == "flows":
            content = [Div(P(_("diagram_generic"), cls="muted"), flow_diagram(_, s.type_slug), cls="card")]
        elif tab == "manuals":
            content = _manuals(req, db, s)
        else:
            tab, content = "guide", _guide(req, db, s, step)
        return _shell(req, db, s, tab, *content)


@rt("/s/{token}/photo/{photo_id}")
def session_photo(req, token: str, photo_id: str):
    with Session() as db:
        s = _load(req, db, token)
        p = db.get(service.Photo, photo_id) if s else None
        if not p or not service.may_see_photo(db, s, p):
            return Response(status_code=404)
    return FileResponse(service.PHOTOS / f"{p.id}.jpg", media_type="image/jpeg",
                        headers={"Cache-Control": "private, max-age=3600"})


@rt("/s/{token}/photo", methods=["post"])
async def post_photo(req, token: str):
    f = await req.form()
    step = f.get("step", "")
    with Session() as db:
        s = _load(req, db, token)
        if not s:
            return _gone()
        upload = f.get("photo")
        content = await upload.read() if hasattr(upload, "read") else b""
        try:
            await run_in_threadpool(service.add_photo, db, s, step, content, f.get("shared") == "1")
        except service.Problem as e:
            return _go(s, step=step, error=e)
    return _go(s, step=step)


@rt("/s/{token}/identify", methods=["post"])
async def post_identify(req, token: str):
    f = await req.form()
    with Session() as db:
        s = _load(req, db, token)
        if not s or not vision.enabled():
            return _gone()
        try:
            await run_in_threadpool(service.identify, db, s, f.get("photo_id"))
        except Exception as e:
            return _go(s, step=f.get("step"), error=e if isinstance(e, service.Problem) else e.__class__.__name__)
    return _go(s, step=f.get("step"))


@rt("/s/{token}/detection/{detection_id}", methods=["post"])
async def post_detection(req, token: str, detection_id: str):
    f = await req.form()
    with Session() as db:
        s = _load(req, db, token)
        if not s:
            return _gone()
        try:
            service.decide_detection(db, s, detection_id, f.get("accept") == "1", f.get("class_slug") or None)
        except service.Problem as e:
            return _go(s, step=f.get("step"), error=e)
    return _go(s, step=f.get("step"))


@rt("/s/{token}/part", methods=["post"])
async def post_part(req, token: str):
    f = await req.form()
    tab = "parts" if f.get("tab") == "parts" else "guide"
    step = "parts" if tab == "guide" else None
    with Session() as db:
        s = _load(req, db, token)
        if not s:
            return _gone()
        try:
            quantity = int(f.get("quantity") or 0) or None
        except ValueError:
            quantity = None
        try:
            part = service.confirm_part(
                db, s, part_id=f.get("part_id") or None, class_slug=f.get("class_slug") or None,
                verdict=f.get("verdict", "present"), name=f.get("name"), manufacturer=f.get("manufacturer"),
                mpn=f.get("mpn"), specs=f.get("specs"), quantity=quantity,
                harvestable=(f.get("harvestable") == "1") if f.get("has_details") else None,
                photo_id=f.get("photo_id") or None)
        except service.Problem as e:
            return _go(s, tab, step, error=e)
    return _go(s, tab, step, anchor=f"p-{part.id}")


@rt("/s/{token}/step", methods=["post"])
async def post_step(req, token: str):
    f = await req.form()
    with Session() as db:
        s = _load(req, db, token)
        if not s:
            return _gone()
        try:
            service.finish_step(db, s, f.get("step"), f.get("note", ""), f.get("skipped_reason", ""),
                                f.get("share_note") == "1")
        except service.Problem as e:
            return _go(s, step=f.get("step"), error=e)
    return _go(s)


@rt("/s/{token}/manual", methods=["post"])
async def post_manual(req, token: str):
    f = await req.form()
    with Session() as db:
        s = _load(req, db, token)
        if not s or not s.model_id or not manuals.enabled():
            return _gone()
        m = db.get(DeviceModel, s.model_id)
        url = None
        try:
            upload = f.get("pdf")
            if hasattr(upload, "read"):
                pdf = await upload.read()
            else:
                url = f.get("url", "")
                key = auth.decrypt(db.get(Workspace, s.workspace_id).ifixit_key_enc)
                pdf = await run_in_threadpool(ifixit.download, key, url)
            if not pdf.startswith(b"%PDF") or len(pdf) > config.MAX_UPLOAD_MB * 1024 * 1024:
                raise service.Problem("PDF only")
            items = await run_in_threadpool(manuals.extract, pdf, f"{TYPES[s.type_slug]['name']} {m.brand} {m.model}")
            manuals.record(db, s.workspace_id, m.id, (f.get("title") or "Manual")[:200], url, items)
        except Exception as e:
            return _go(s, "manuals", error=e if isinstance(e, service.Problem) else e.__class__.__name__)
    return _go(s, "manuals", ok=len(items))


@rt("/s/{token}/export")
def export(req, token: str):
    """The documented teardown as Markdown: the start of a repair guide."""
    with Session() as db:
        s = _load(req, db, token)
        if not s:
            return _gone()
        _ = t(_lang(req, s))
        m = db.get(DeviceModel, s.model_id) if s.model_id else None
        name = f"{m.brand} {m.model}" if m else TYPES[s.type_slug]["name"]
        done = service.steps_done(db, s)
        out = [f"# {name}: {_('p_' + s.purpose)}", ""]
        for i, (k, _p, _sh) in enumerate(steps_for(s.purpose), 1):
            row = done.get(k)
            out += [f"## {i}. {_('s_' + k)}", "", (row.note or "") if row else "", ""]
            out += [f"![photo]({config.PUBLIC_URL}/s/{s.token}/photo/{p.id})" for p in service.photos_of(db, s, k)]
        data = bom.build(db, s.type_slug, model_id=s.model_id, session_id=s.id)
        out += ["", f"## {_('parts')}", ""]
        out += [f"- {x['name']} ({_('st_' + x['status'])})" + (f" `{x['mpn']}`" if x["mpn"] else "")
                for x in data["lines"] if x["status"] != "generic"]
    return Response("\n".join(out), media_type="text/markdown; charset=utf-8",
                    headers={"Content-Disposition": 'attachment; filename="teardown.md"'})
