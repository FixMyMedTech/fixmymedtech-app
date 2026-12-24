# api.py — /api/v1, authenticated with a workspace key (Authorization: Bearer).
# This is how Fix My MedTech, or any other platform, uses the service.
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import or_, select

from app import bom, config, service
from app.auth import workspace_for_key
from app.db import DeviceModel, Detection, Photo, Session, TeardownSession
from app.library import TYPES
from app.manuals import record

router = APIRouter(prefix="/api/v1")


def get_db():
    with Session() as db:
        yield db


def workspace(authorization: str = Header(""), db=Depends(get_db)):
    ws = workspace_for_key(db, authorization.removeprefix("Bearer ").strip())
    if not ws:
        raise HTTPException(401, "Missing or unknown workspace key")
    return ws


def _own_session(db, ws, session_id: str) -> TeardownSession:
    s = db.get(TeardownSession, session_id)
    if not s or s.workspace_id != ws.id:
        raise HTTPException(404, "Session not found")
    return s


def _check(fn, *a, **kw):
    try:
        return fn(*a, **kw)
    except service.Problem as e:
        raise HTTPException(400, str(e))


@router.get("/device-types")
def device_types(ws=Depends(workspace)):
    return [{"slug": s, "name": t["name"], "ifixit_category": t.get("ifixit_category"),
             "parts": len(t["parts"]), "manuals_checked": len(t.get("validation", []))}
            for s, t in sorted(TYPES.items())]


@router.get("/bom")
def get_bom(type: Optional[str] = None, brand: Optional[str] = None, model: Optional[str] = None,
            ws=Depends(workspace), db=Depends(get_db)):
    """Specific bill of materials for a brand and model, or the generic one for
    a device type. Each line says how sure we are and why."""
    m = None
    if brand and model:
        q = select(DeviceModel).where(DeviceModel.brand_key == bom.key(brand),
                                      DeviceModel.model_key == bom.key(model))
        if type:
            q = q.where(DeviceModel.type_slug == type)
        m = db.scalar(q)
    type_slug = type or (m.type_slug if m else None)
    if type_slug not in TYPES:
        raise HTTPException(404, "Unknown model; pass type=<device type> for the generic list")
    out = bom.build(db, type_slug, model_id=m.id if m else None)
    out["model"] = {"brand": m.brand, "model": m.model} if m else None
    return out


class SessionIn(BaseModel):
    type: Optional[str] = None
    type_hint: Optional[str] = None   # free text used to guess the type
    brand: Optional[str] = None
    model: Optional[str] = None
    serial_number: Optional[str] = None
    purpose: str = "repair"
    engineer: Optional[str] = None
    external_ref: Optional[str] = None
    return_url: Optional[str] = None
    lang: str = "en"


def _session_dict(db, s):
    m = db.get(DeviceModel, s.model_id) if s.model_id else None
    done = service.steps_done(db, s)
    return {"id": s.id, "url": f"{config.PUBLIC_URL}/s/{s.token}", "type": s.type_slug,
            "brand": m.brand if m else None, "model": m.model if m else None,
            "purpose": s.purpose, "external_ref": s.external_ref,
            "steps_done": sorted(done), "closed": bool(s.closed_at),
            "created_at": s.created_at.isoformat()}


@router.post("/sessions")
def create_session(body: SessionIn, ws=Depends(workspace), db=Depends(get_db)):
    """Start a guided teardown. Send the engineer to `url`; no account needed."""
    data = body.model_dump()
    s = _check(service.create_session, db, ws, type_slug=data.pop("type"), **data)
    return _session_dict(db, s)


@router.get("/sessions")
def list_sessions(external_ref: Optional[str] = None, ws=Depends(workspace), db=Depends(get_db)):
    q = select(TeardownSession).where(TeardownSession.workspace_id == ws.id)
    if external_ref:
        q = q.where(TeardownSession.external_ref == external_ref)
    return [_session_dict(db, s) for s in db.scalars(q.order_by(TeardownSession.created_at.desc()).limit(100))]


@router.get("/sessions/{session_id}")
def get_session(session_id: str, ws=Depends(workspace), db=Depends(get_db)):
    s = _own_session(db, ws, session_id)
    out = _session_dict(db, s)
    out["bom"] = bom.build(db, s.type_slug, model_id=s.model_id, session_id=s.id)
    out["photos"] = [{"id": p.id, "step": p.step_key, "shared": p.shared} for p in service.photos_of(db, s)]
    return out


@router.post("/sessions/{session_id}/photos")
def add_photo(session_id: str, step: str = Form(...), shared: bool = Form(False),
              photo: UploadFile = File(...), ws=Depends(workspace), db=Depends(get_db)):
    s = _own_session(db, ws, session_id)
    content = photo.file.read(config.MAX_UPLOAD_MB * 1024 * 1024 + 1)
    p = _check(service.add_photo, db, s, step, content, shared)
    return {"id": p.id, "width": p.width, "height": p.height}


@router.post("/sessions/{session_id}/photos/{photo_id}/identify")
def identify(session_id: str, photo_id: str, ws=Depends(workspace), db=Depends(get_db)):
    s = _own_session(db, ws, session_id)
    if not service.vision.enabled():
        raise HTTPException(503, "No image model configured")
    _check(service.identify, db, s, photo_id)
    return [{"id": d.id, "box": [d.x, d.y, d.w, d.h], "class": d.class_slug, "text": d.text,
             "confidence": d.confidence, "status": d.status}
            for d in db.scalars(select(Detection).where(Detection.photo_id == photo_id))]


class PartIn(BaseModel):
    part_id: Optional[str] = None
    class_slug: Optional[str] = Field(None, alias="class")
    verdict: str = "present"
    name: Optional[str] = None
    manufacturer: Optional[str] = None
    mpn: Optional[str] = None
    oem_part_number: Optional[str] = None
    specs: Optional[str] = None
    quantity: Optional[int] = None
    harvestable: Optional[bool] = None
    photo_id: Optional[str] = None


@router.post("/sessions/{session_id}/parts")
def confirm_part(session_id: str, body: PartIn, ws=Depends(workspace), db=Depends(get_db)):
    """An engineer's answer about one part, sent from the caller's own interface."""
    s = _own_session(db, ws, session_id)
    part = _check(service.confirm_part, db, s, **body.model_dump())
    return {"part_id": part.id}


class ManualPart(BaseModel):
    name: str
    class_slug: Optional[str] = None
    part_number: Optional[str] = None
    quantity: int = 1
    page: Optional[int] = None


class ManualIn(BaseModel):
    type: str
    brand: str
    model: str
    title: str
    url: Optional[str] = None
    parts: list[ManualPart]


@router.post("/manuals/parts")
def manual_parts(body: ManualIn, ws=Depends(workspace), db=Depends(get_db)):
    """Add parts you extracted from a manual with your own tools."""
    if body.type not in TYPES:
        raise HTTPException(400, "Unknown device type")
    m = bom.find_or_create_model(db, body.brand, body.model, body.type)
    if not m:
        raise HTTPException(400, "Brand and model are required")
    url = body.url if (body.url or "").startswith(("http://", "https://")) else None
    manual = record(db, ws.id, m.id, body.title, url, [p.model_dump() for p in body.parts])
    return {"manual_id": manual.id}


@router.get("/dataset")
def dataset(ws=Depends(workspace), db=Depends(get_db)):
    """Boxes a person accepted or rejected, to evaluate or train your own image
    models: your own photos, plus photos others chose to share."""
    rows = db.execute(
        select(Detection, Photo, TeardownSession.type_slug)
        .join(Photo, Photo.id == Detection.photo_id)
        .join(TeardownSession, TeardownSession.id == Photo.session_id)
        .where(Detection.status != "pending",
               or_(TeardownSession.workspace_id == ws.id, Photo.shared.is_(True)))
        .limit(5000)).all()
    return [{"photo": f"/api/v1/photos/{p.id}", "device_type": t, "box": [d.x, d.y, d.w, d.h],
             "class": d.class_slug, "text": d.text, "accepted": d.status == "accepted"} for d, p, t in rows]


@router.get("/photos/{photo_id}")
def get_photo(photo_id: str, ws=Depends(workspace), db=Depends(get_db)):
    p = db.get(Photo, photo_id)
    if not p or not (p.shared or db.get(TeardownSession, p.session_id).workspace_id == ws.id):
        raise HTTPException(404, "Photo not found")
    return FileResponse(service.PHOTOS / f"{p.id}.jpg", media_type="image/jpeg")
