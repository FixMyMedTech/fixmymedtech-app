# pages.py — /device/{id}/teardown: hand a device over to the Parts & Teardown
# service. The platform sends brand, model and category; the service runs the
# guided teardown and keeps the parts lists.
import httpx
from fasthtml.common import *
from starlette.responses import RedirectResponse

import features.auth.api as auth_api
import features.auth.helper as auth_helper
import features.devices.api as devices_api
import features.parts.api as parts_api
from components import page_shell
from i18n import t as make_t

rt = APIRouter()
PURPOSES = ("repair", "maintenance", "documentation", "harvest")


def _origin(req) -> str:
    host = (req.headers.get("x-forwarded-host") or "").strip()
    if not host:
        return str(req.base_url).rstrip("/")
    return f'{req.headers.get("x-forwarded-proto") or "http"}://{host}'


async def _device(req, token, device_id):
    return (await devices_api.get_device(token, device_id)).get("device", {})


@rt("/device/{device_id}/teardown", methods=["get"])
async def teardown_page(req, device_id: str, error: str = ""):
    token, redirect = auth_helper.require_auth(req)
    if redirect: return redirect
    lang = req.session.get("lang", "en")
    _ = make_t(lang)
    if not parts_api.enabled():
        return RedirectResponse(f"/device/{device_id}", status_code=303)
    try:
        d = await _device(req, token, device_id)
    except httpx.HTTPError:
        return RedirectResponse(f"/device/{device_id}", status_code=303)
    types, known = [], None
    try:
        types = await parts_api.device_types()
        if d.get("manufacturer") and d.get("model"):
            known = await parts_api.bom(d["manufacturer"], d["model"])
    except httpx.HTTPError:
        error = "unreachable"
    content = Div(
        A(_("parts.back_device"), href=f"/device/{device_id}",
          style="font-size:.875rem;color:var(--c-text-3);text-decoration:none;display:inline-block;margin-bottom:14px;"),
        H1(f'{_("parts.title")}: {d.get("name", "")}', style="margin-bottom:4px;"),
        P(" ".join(x for x in (d.get("manufacturer"), d.get("model")) if x), style="color:var(--c-text-3);"),
        Div(_(f"parts.err_{error}"), cls="alert alert-error", style="margin-bottom:14px;") if error else "",
        Div(P(_("parts.intro"), style="margin-bottom:8px;"),
            P(f'{known["confirmed"]} / {known["total"]} {_("parts.confirmed")}', style="font-weight:600;")
            if known else P(_("parts.unknown_model"), style="color:var(--c-text-3);"),
            Form(
                Div(Label(_("parts.type"), cls="label"),
                    Select(Option(_("parts.type_auto"), value=""),
                           *[Option(x["name"], value=x["slug"],
                                    selected=bool(known) and x["slug"] == known["device_type"]["slug"])
                             for x in types], name="type", cls="input"), cls="form-group"),
                Div(Label(_("parts.purpose"), cls="label"),
                    Select(*[Option(_(f"parts.p_{p}"), value=p) for p in PURPOSES], name="purpose", cls="input"),
                    cls="form-group"),
                Button(_("parts.start"), type="submit", cls="btn btn-primary"),
                method="post", action=f"/device/{device_id}/teardown",
            ),
            cls="card", style="max-width:560px;"),
    )
    return page_shell(content, current="/devices", lang=lang, title=f'{_("parts.title")} · FixMyMedTech')


@rt("/device/{device_id}/teardown", methods=["post"])
async def teardown_start(req, device_id: str):
    token, redirect = auth_helper.require_auth(req)
    if redirect: return redirect
    lang = req.session.get("lang", "en")
    form = await req.form()
    if not parts_api.enabled():
        return RedirectResponse(f"/device/{device_id}", status_code=303)
    try:
        d = await _device(req, token, device_id)
        me = await auth_api.get_me(token)
        category = d.get("category") or {}
        session = await parts_api.create_session({
            "type": form.get("type") or None,
            "type_hint": f'{category.get("slug", "")} {category.get("name", "")} {d.get("name", "")}',
            "brand": d.get("manufacturer"), "model": d.get("model"),
            "serial_number": d.get("serial_number"), "purpose": form.get("purpose") or "repair",
            "engineer": me.get("full_name") or me.get("username"),
            "external_ref": device_id, "return_url": f"{_origin(req)}/device/{device_id}", "lang": lang,
        })
    except httpx.HTTPStatusError as e:
        error = "type" if e.response.status_code == 400 else "unreachable"
        return RedirectResponse(f"/device/{device_id}/teardown?error={error}", status_code=303)
    except httpx.HTTPError:
        return RedirectResponse(f"/device/{device_id}/teardown?error=unreachable", status_code=303)
    return RedirectResponse(session["url"], status_code=303)
