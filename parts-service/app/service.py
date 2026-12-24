# service.py — the actions, shared by the API and the web pages.
import io
from datetime import timedelta

from PIL import Image, ImageOps, UnidentifiedImageError
from sqlalchemy import select

from app import bom, config, vision
from app.db import (DeviceModel, Detection, Evidence, Part, Photo, Step, TeardownSession, now)
from app.library import CLASSES, TYPES, class_name, guess_type
from app.workflow import KEYS, PURPOSES, steps_for

PHOTOS = config.STORAGE_DIR / "photos"
SESSION_DAYS = 30


class Problem(ValueError):
    pass


def create_session(db, workspace, *, type_slug=None, brand=None, model=None, purpose="repair",
                   engineer=None, serial_number=None, external_ref=None, return_url=None, lang="en",
                   type_hint=None) -> TeardownSession:
    if not type_slug:
        known = None
        if brand and model:
            known = db.scalar(select(DeviceModel).where(DeviceModel.brand_key == bom.key(brand),
                                                        DeviceModel.model_key == bom.key(model)))
        type_slug = known.type_slug if known else guess_type(type_hint or "")
    if type_slug not in TYPES:
        raise Problem("Unknown device type; pass one of GET /api/v1/device-types")
    if return_url and not return_url.startswith(("http://", "https://")):
        return_url = None
    m = bom.find_or_create_model(db, brand, model, type_slug)
    s = TeardownSession(workspace_id=workspace.id, model_id=m.id if m else None, type_slug=type_slug,
                        purpose=purpose if purpose in PURPOSES else "repair", engineer=engineer,
                        serial_number=serial_number, external_ref=external_ref, return_url=return_url,
                        lang=lang if lang in ("en", "fr", "es") else "en")
    db.add(s)
    db.commit()
    return s


def session_by_token(db, token: str):
    s = db.scalar(select(TeardownSession).where(TeardownSession.token == token))
    if s and s.created_at.replace(tzinfo=now().tzinfo) < now() - timedelta(days=SESSION_DAYS):
        return None
    return s


def steps_done(db, s) -> dict:
    return {x.key: x for x in db.scalars(select(Step).where(Step.session_id == s.id))}


def photos_of(db, s, step_key: str = None) -> list:
    q = select(Photo).where(Photo.session_id == s.id).order_by(Photo.created_at)
    if step_key:
        q = q.where(Photo.step_key == step_key)
    return db.scalars(q).all()


def add_photo(db, s, step_key: str, content: bytes, shared: bool) -> Photo:
    """Re-encode every upload: it checks that it is an image, bounds its size
    and drops the metadata (a phone writes its GPS position into each photo)."""
    if step_key not in KEYS:
        raise Problem("Unknown step")
    if len(content) > config.MAX_UPLOAD_MB * 1024 * 1024:
        raise Problem("Photo too large")
    try:
        img = ImageOps.exif_transpose(Image.open(io.BytesIO(content))).convert("RGB")
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        raise Problem("That file is not a photo")
    img.thumbnail((2200, 2200))
    p = Photo(session_id=s.id, step_key=step_key, width=img.width, height=img.height, shared=shared)
    db.add(p)
    db.flush()
    PHOTOS.mkdir(parents=True, exist_ok=True)
    img.save(PHOTOS / f"{p.id}.jpg", "JPEG", quality=85)
    db.commit()
    return p


def finish_step(db, s, step_key: str, note: str = "", skipped_reason: str = "", share_note: bool = False):
    step = next((x for x in steps_for(s.purpose) if x[0] == step_key), None)
    if not step:
        raise Problem("Unknown step")
    if step[1] and not photos_of(db, s, step_key) and not (skipped_reason or "").strip():
        raise Problem("need_photo")
    row = steps_done(db, s).get(step_key) or Step(session_id=s.id, key=step_key)
    row.note = (note or "").strip() or None
    row.skipped_reason = (skipped_reason or "").strip() or None
    row.share_note = share_note
    row.done_at = now()
    db.add(row)
    if len([k for k in steps_done(db, s)]) >= len(steps_for(s.purpose)):
        s.closed_at = now()
        db.add(s)
    db.commit()


def tips(db, s, step_key: str) -> dict:
    """What earlier sessions on this model left for this step."""
    if not s.model_id:
        return {"notes": [], "photos": []}
    others = (TeardownSession.model_id == s.model_id, TeardownSession.id != s.id)
    notes = db.scalars(select(Step.note).join(TeardownSession, TeardownSession.id == Step.session_id)
                       .where(*others, Step.key == step_key, Step.share_note.is_(True), Step.note.isnot(None))
                       .order_by(Step.done_at.desc()).limit(5)).all()
    photos = db.scalars(select(Photo).join(TeardownSession, TeardownSession.id == Photo.session_id)
                        .where(*others, Photo.step_key == step_key, Photo.shared.is_(True))
                        .order_by(Photo.created_at.desc()).limit(4)).all()
    return {"notes": notes, "photos": photos}


def may_see_photo(db, s, photo: Photo) -> bool:
    if photo.session_id == s.id:
        return True
    owner = db.get(TeardownSession, photo.session_id)
    return bool(photo.shared and s.model_id and owner.model_id == s.model_id)


def own_photo(db, s, photo_id: str) -> Photo:
    p = db.get(Photo, photo_id) if photo_id else None
    if not p or p.session_id != s.id:
        raise Problem("Photo not found")
    return p


def identify(db, s, photo_id: str) -> int:
    p = own_photo(db, s, photo_id)
    m = db.get(DeviceModel, s.model_id) if s.model_id else None
    device = TYPES[s.type_slug]["name"] + (f", {m.brand} {m.model}" if m else "")
    found = vision.identify((PHOTOS / f"{p.id}.jpg").read_bytes(), device)
    db.query(Detection).filter(Detection.photo_id == p.id, Detection.status == "pending").delete()
    for d in found:
        db.add(Detection(photo_id=p.id, **d))
    db.commit()
    return len(found)


def _part_in_session(db, s, part_id: str) -> Part:
    p = db.get(Part, part_id) if part_id else None
    if not p or not ((s.model_id and p.model_id == s.model_id) or p.session_id == s.id):
        raise Problem("Part not found")
    return p


def confirm_part(db, s, *, part_id=None, class_slug=None, verdict="present", name=None,
                 manufacturer=None, mpn=None, oem_part_number=None, specs=None, quantity=None,
                 harvestable=None, photo_id=None) -> Part:
    """An engineer says a part is (or isn't) in the device. A generic template
    line becomes a specific line of the model the first time someone answers."""
    if verdict not in ("present", "absent"):
        raise Problem("Verdict must be present or absent")
    if class_slug and class_slug not in CLASSES:
        raise Problem("Unknown part class")
    if photo_id:
        own_photo(db, s, photo_id)
    scope = (Part.model_id == s.model_id) if s.model_id else (Part.session_id == s.id)
    if part_id:
        part = _part_in_session(db, s, part_id)
    else:
        number = bom.key(mpn)
        same = db.scalars(select(Part).where(scope, Part.class_slug == class_slug)).all() if class_slug else []
        # A different part number is a different part, not a new answer about the old one.
        part = next((p for p in same if not number or not p.mpn or bom.key(p.mpn) == number), None)
    if not part:
        label = (name or "").strip() or (class_name(class_slug) if class_slug else "")
        if not label:
            raise Problem("Give the part a name or a part class")
        part = Part(model_id=s.model_id, session_id=None if s.model_id else s.id, class_slug=class_slug,
                    name=label)
        db.add(part)
        db.flush()
    for attr, val in (("name", name), ("manufacturer", manufacturer), ("mpn", mpn),
                      ("oem_part_number", oem_part_number), ("specs", specs)):
        if val and val.strip():
            setattr(part, attr, val.strip()[:300])
    if quantity:
        part.quantity = max(1, int(quantity))
    if harvestable is not None:
        part.harvestable = harvestable
    db.add(Evidence(part_id=part.id, workspace_id=s.workspace_id, session_id=s.id, method="engineer",
                    verdict=verdict, photo_id=photo_id, who=s.engineer))
    db.commit()
    return part


def decide_detection(db, s, detection_id: str, accept: bool, class_slug: str = None):
    d = db.get(Detection, detection_id)
    if not d:
        raise Problem("Not found")
    own_photo(db, s, d.photo_id)
    if accept:
        if class_slug:
            d.class_slug = class_slug
        if not d.class_slug:
            raise Problem("Choose what this part is")
        confirm_part(db, s, class_slug=d.class_slug, specs=d.text or None, photo_id=d.photo_id)
    d.status = "accepted" if accept else "rejected"
    db.commit()
