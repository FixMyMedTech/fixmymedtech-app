from fasthtml.common import *
from starlette.responses import RedirectResponse
import os
from dotenv import load_dotenv

load_dotenv()

# __ API imports __
import features.auth.helper as auth_helper

from components import page_shell, pub_shell, lucide, user_worlds
from i18n import t as make_t
rt = APIRouter()

# ══════════════════════════════════════════════════════════════
# HOME — welcome page shown after login
# ══════════════════════════════════════════════════════════════


@rt("/")
async def get(req):
    return RedirectResponse("/home", status_code=302)


@rt("/home")
async def get(req):
    lang = req.session.get("lang", "en")
    _ = make_t(lang)

    token, redirect = auth_helper.require_auth(req)

    # Platform brief: a hero with the two main actions, then one door per
    # world the account has (signed in only). For now there is one world,
    # Equipment, and clinics and engineers see the same page.
    def door(w):
        return A(Span(lucide(w["icon"]), cls="door-ico"), B(w["label"]),
                 P(_(f"home.door_{w['key']}")),
                 Div(*[Span(lucide(icon), label) for _href, icon, label in w["links"]
                       if _href != "/home"][:4], cls="door-links"),
                 href="/dashboard", cls=f"door w-{w['key']}")

    if redirect:
        # Visitors: scan a device first, then ask to join or log in.
        actions = (A(lucide("qr"), _("home.scan_cta"), href="/scan", cls="btn btn-light"),
                   A(_("login.signup_link_action"), href="/join", cls="btn btn-ghost-light"),
                   A(_("login.signin"), href="/login", cls="btn btn-ghost-light"))
    else:
        actions = (A(lucide("qr"), _("home.scan_cta"), href="/new_device", cls="btn btn-light"),
                   A(_("home.devices_cta"), href="/devices", cls="btn btn-ghost-light"))
    landing = Div(
        Div(
            Div(H1(_("home.welcome")), P(_("home.subtitle"))),
            Div(*actions, style="display:flex;gap:10px;flex-wrap:wrap;"),
            cls="hero",
        ),
        Div(*[door(w) for w in user_worlds(lang)], cls="doors") if not redirect else "",
        style="max-width:960px;",
    )

    if redirect:
        # The public shell has no sidebar or padding: centre the hero in the
        # space under the fixed top bar.
        centred = Div(
            Div(landing, style="width:100%;max-width:960px;"),
            style="flex:1;display:flex;align-items:center;justify-content:center;min-height:100vh;"
                  "box-sizing:border-box;padding:calc(var(--topbar-h) + 24px) 16px 48px;",
        )
        return pub_shell(centred, title=_("title.home"), lang=lang)

    return page_shell(landing, current="/home", title=_("title.home"), lang=lang)