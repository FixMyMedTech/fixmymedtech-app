# routers/community.py
#
# Requests to join the community, sent from the public /join page.
#
#   POST /api/community/join-requests   public, no login
#
# No account is created. The request is stored and a member of the team
# contacts the person by email, then follows the request up in SQLAdmin
# (Community join requests: new → contacted → accepted / declined).
#
# A second request from the same email while one is still "new" updates that
# request instead of adding a row. The response is the same either way, so
# the endpoint never tells a visitor whether an email has already asked.

import time
from collections import deque
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from config.db_config import get_db
from models.models import CommunityJoinRequest

router = APIRouter()

KINDS = ("engineer", "student", "clinician", "other")
LANGS = ("en", "es", "fr")


# ── rate limiting ────────────────────────────────────────────────────────────
#
# In-memory, per backend process (single uvicorn worker), as in feedback.py.
# Requests all arrive from the frontend container, so the caller's IP says
# nothing about the visitor: one global budget caps how fast anyone can fill
# the table.

RATE_WINDOW = 3600
RATE_LIMIT = 60
_hits: deque = deque()


def _allow() -> bool:
    now = time.monotonic()
    while _hits and now - _hits[0] > RATE_WINDOW:
        _hits.popleft()
    if len(_hits) >= RATE_LIMIT:
        return False
    _hits.append(now)
    return True


class JoinRequestIn(BaseModel):
    full_name: str = Field(min_length=1, max_length=200)
    email: EmailStr
    country: str = Field(min_length=1, max_length=100)
    city: str = Field(min_length=1, max_length=120)
    kind: str = "other"
    organisation: Optional[str] = Field(default=None, max_length=200)
    country_trained: Optional[str] = Field(default=None, max_length=100)
    motivation: Optional[str] = Field(default=None, max_length=1000)
    heard_from: Optional[str] = Field(default=None, max_length=200)
    ref: Optional[str] = Field(default=None, max_length=100)
    lang: Optional[str] = None
    contact_ok: bool = False


def _clean(value: Optional[str]) -> Optional[str]:
    value = (value or "").strip()
    return value or None


@router.post("/join-requests", status_code=201)
async def create_join_request(body: JoinRequestIn, db: AsyncSession = Depends(get_db)):
    if not body.contact_ok:
        raise HTTPException(status_code=400, detail="contact_consent_required")
    if not body.full_name.strip() or not body.country.strip() or not body.city.strip():
        raise HTTPException(status_code=400, detail="missing_fields")
    if not _allow():
        raise HTTPException(status_code=429, detail="too_many_requests")

    email = str(body.email).strip().lower()
    fields = {
        "full_name": body.full_name.strip(),
        "country": body.country.strip(),
        "city": body.city.strip(),
        "kind": body.kind if body.kind in KINDS else "other",
        "organisation": _clean(body.organisation),
        "country_trained": _clean(body.country_trained),
        "motivation": _clean(body.motivation),
        "heard_from": _clean(body.heard_from),
        "ref": _clean(body.ref),
        "lang": body.lang if body.lang in LANGS else None,
        "contact_ok": True,
    }

    existing = await db.scalar(
        select(CommunityJoinRequest)
        .where(func.lower(CommunityJoinRequest.email) == email,
               CommunityJoinRequest.status == "new")
        .order_by(CommunityJoinRequest.created_at.desc())
        .limit(1)
    )
    if existing:
        for key, value in fields.items():
            setattr(existing, key, value)
    else:
        db.add(CommunityJoinRequest(email=email, status="new", **fields))
    await db.commit()
    return {"ok": True}
