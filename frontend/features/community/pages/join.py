# pages/join.py — ask to join the community.
#
#   /join          the request form (public). /join?ref=<username> credits the
#                  member who shared the link.
#   /join/thanks   shown after the request is sent.
#
# No account is created here: the request is stored (routers/community.py)
# and a member of the team contacts the person by email. /signup still
# creates accounts directly.

import httpx
from fasthtml.common import *
from starlette.responses import RedirectResponse

import features.auth.helper as auth_helper
import features.community.api as community_api
from components import auth_shell
from countries import COUNTRIES
from i18n import t as make_t

rt = APIRouter()

KINDS = ("engineer", "student", "clinician", "other")
FIELDS = ("full_name", "email", "country", "city", "kind", "organisation", "country_trained",
          "motivation", "heard_from", "ref", "contact_ok")


def _field(label, control, for_):
    return Div(Label(label, cls="label", for_=for_), control, cls="form-group")


def _country_select(name, value, _, required=False):
    return Select(
        Option(_("join.choose_country"), value=""),
        *[Option(c, value=c, selected=(c == value)) for c in COUNTRIES],
        name=name, id=name, cls="input", required=required,
    )


def _page(content, _, lang):
    return auth_shell(Div(content, style="padding:0 16px;"), title=_("join.page_title"), lang=lang)


def _form(_, values=None, errors=None, ref=""):
    v = values or {}
    kind = v.get("kind") or "engineer"
    return Form(
        Div(
            Div(H1(_("join.title")), P(_("join.subtitle")), cls="cj-hero"),
            *[Div(e, cls="alert alert-error", role="alert") for e in (errors or [])],
            Div(
                _field(_("join.full_name"), Input(id="full_name", name="full_name", cls="input", required=True,
                                                  maxlength="200", autocomplete="name",
                                                  value=v.get("full_name", "")), "full_name"),
                _field(_("join.email"), Input(id="email", name="email", type="email", cls="input", required=True,
                                              autocomplete="email", value=v.get("email", "")), "email"),
                cls="form-row",
            ),
            Div(
                _field(_("join.country"), _country_select("country", v.get("country", ""), _, required=True),
                       "country"),
                _field(_("join.city"), Input(id="city", name="city", cls="input", required=True, maxlength="120",
                                             autocomplete="address-level2", value=v.get("city", "")), "city"),
                cls="form-row",
            ),
            Fieldset(
                Legend(_("join.kind"), cls="label"),
                Div(*[Label(Input(type="radio", name="kind", value=k, checked=(k == kind)), _(f"join.kind_{k}"),
                            cls="cj-choice") for k in KINDS], cls="cj-pills"),
                style="border:0;margin:0 0 14px;padding:0;",
            ),
            Div(
                _field(_("join.organisation"), Input(id="organisation", name="organisation", cls="input",
                                                     maxlength="200", value=v.get("organisation", "")),
                       "organisation"),
                _field(_("join.country_trained"),
                       _country_select("country_trained", v.get("country_trained", ""), _), "country_trained"),
                cls="form-row",
            ),
            _field(_("join.motivation"), Textarea(v.get("motivation", ""), id="motivation", name="motivation",
                                                  rows="3", cls="input", maxlength="1000"), "motivation"),
            _field(_("join.heard_from"), Input(id="heard_from", name="heard_from", cls="input", maxlength="200",
                                               value=v.get("heard_from", "")), "heard_from"),
            Label(Input(type="checkbox", name="contact_ok", value="1", required=True,
                        checked=bool(v.get("contact_ok"))),
                  Span(_("join.contact_ok")),
                  style="display:flex;gap:8px;align-items:flex-start;font-size:12px;color:var(--text-muted);margin-bottom:14px;"),
            Input(type="hidden", name="ref", value=ref),
            Button(_("join.submit"), type="submit", cls="btn btn-primary", style="width:100%;min-height:44px;"),
            P(_("join.have_account"), " ", A(_("join.login"), href="/login"),
              cls="cj-small", style="text-align:center;margin-top:12px;"),
            cls="cj cj-narrow cj-card", style="margin:40px auto;",
        ),
        method="post", action="/join",
    )


@rt("/join")
async def get(req, ref: str = ""):
    if auth_helper.get_token(req):
        return RedirectResponse("/home", status_code=302)
    lang = req.session.get("lang", "en")
    _ = make_t(lang)
    return _page(_form(_, ref=ref[:100]), _, lang)


@rt("/join")
async def post(req):
    lang = req.session.get("lang", "en")
    _ = make_t(lang)
    form = await req.form()
    v = {k: (form.get(k) or "").strip() for k in FIELDS}
    errors = []
    if not v["full_name"]:
        errors.append(_("join.error_name"))
    if "@" not in v["email"]:
        errors.append(_("join.error_email"))
    if not v["country"] or not v["city"]:
        errors.append(_("join.error_place"))
    if v["kind"] not in KINDS:
        v["kind"] = "other"
    if not v["contact_ok"]:
        errors.append(_("join.error_contact"))

    if not errors:
        payload = {k: v[k] or None for k in FIELDS if k != "contact_ok"}
        payload.update(contact_ok=True, lang=lang)
        try:
            await community_api.send_join_request(payload)
            return RedirectResponse("/join/thanks", status_code=303)
        except httpx.HTTPStatusError as e:
            code = e.response.status_code
            if code == 422:
                errors.append(_("join.error_email"))
            elif code == 429:
                errors.append(_("join.error_busy"))
            else:
                errors.append(_("join.error_generic"))
        except Exception:
            errors.append(_("join.error_generic"))

    return _page(_form(_, values=v, errors=errors, ref=v.get("ref", "")), _, lang)


@rt("/join/thanks")
async def get(req):
    lang = req.session.get("lang", "en")
    _ = make_t(lang)
    return _page(
        Div(
            Div(H1(_("join.thanks_title")), P(_("join.thanks_body")), cls="cj-hero"),
            P(_("join.thanks_next")),
            A(_("join.thanks_home"), href="/", cls="btn btn-secondary", style="align-self:flex-start;"),
            cls="cj cj-narrow cj-card", style="margin:40px auto;",
        ),
        _, lang,
    )
