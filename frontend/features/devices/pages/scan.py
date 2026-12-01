# pages/scan.py — scan a device's QR label without logging in.
#
#   /scan          camera scanner + manual entry (public)
#   /scan/go       ?code=<scanned text or UID> → the device's public page /d/{id}
#
# Signed-in users who want to register a device use /new_device instead.

import re
from urllib.parse import quote, urlparse

from fasthtml.common import *
from starlette.responses import RedirectResponse

from components import pub_shell, qr_scanner_component
from i18n import t as make_t

rt = APIRouter()

_UID_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", re.I)


def device_id_from_code(code: str) -> str:
    """A QR label holds the device's public URL (…/d/<uid>); a manual entry is
    the bare UID. Return the UID, or "" if the code holds none."""
    code = (code or "").strip()
    parts = [p for p in urlparse(code).path.split("/") if p]
    uid = parts[-1] if parts else code
    return uid.lower() if _UID_RE.match(uid) else ""


@rt("/scan")
async def get(req, error: str = "", code: str = ""):
    lang = req.session.get("lang", "en")
    _ = make_t(lang)
    content = Div(
        Div(
            Script(src="https://cdnjs.cloudflare.com/ajax/libs/html5-qrcode/2.3.8/html5-qrcode.min.js"),
            H1(_("scan.title"), style="font-size:1.5rem;margin-bottom:6px;"),
            P(_("scan.desc"), style="color:var(--text-muted);margin-bottom:16px;"),
            qr_scanner_component(target_url="/scan/go", lang=lang,
                                 error=_("scan.invalid") if error else "", value=code[:200]),
            cls="card", style="text-align:center;padding:32px 24px;width:100%;max-width:440px;",
        ),
        style="flex:1;display:flex;align-items:center;justify-content:center;min-height:100vh;"
              "box-sizing:border-box;padding:calc(var(--topbar-h) + 24px) 16px 48px;",
    )
    return pub_shell(content, title=_("scan.title"), lang=lang)


@rt("/scan/go")
async def get(req, code: str = ""):
    device_id = device_id_from_code(code)
    if not device_id:
        return RedirectResponse(f"/scan?error=1&code={quote(code[:200])}", status_code=302)
    return RedirectResponse(f"/d/{device_id}", status_code=302)
