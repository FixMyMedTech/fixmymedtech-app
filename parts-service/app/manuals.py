# manuals.py — pull the parts list out of a manual, with the page of each entry.
import base64

from sqlalchemy import select

from app import config
from app.db import Evidence, Manual, Part
from app.library import CLASSES
from app.vision import ask_claude
from app.bom import key

PROMPT = """This is a manual for the {device}. Extract every hardware part of the
device that the document names, from parts lists, exploded views and service
descriptions. Skip screws, washers, labels, packaging and optional accessories.
For each part give: its name as written, the part class slug from the list below
that fits best (or "other"), the manufacturer part number or order number if
printed (else empty), the quantity (1 if not stated), and the PDF page number
where it appears. Only report what the document says. If the manual is for a
different device, return an empty list.

Part classes:
{classes}"""

SCHEMA = {
    "type": "object", "additionalProperties": False, "required": ["parts"],
    "properties": {"parts": {"type": "array", "items": {
        "type": "object", "additionalProperties": False,
        "required": ["name", "class_slug", "part_number", "quantity", "page"],
        "properties": {"name": {"type": "string"}, "class_slug": {"type": "string"},
                       "part_number": {"type": "string"}, "quantity": {"type": "integer"},
                       "page": {"type": "integer"}}}}},
}


def enabled() -> bool:
    return bool(config.ANTHROPIC_API_KEY)


def extract(pdf: bytes, device: str) -> list[dict]:
    classes = "\n".join(f"{s}: {c['name']}" for s, c in CLASSES.items())
    return ask_claude([
        {"type": "document", "source": {"type": "base64", "media_type": "application/pdf",
                                        "data": base64.standard_b64encode(pdf).decode()}},
        {"type": "text", "text": PROMPT.format(device=device, classes=classes)},
    ], SCHEMA, max_tokens=64000)["parts"]


def record(db, workspace_id: str, model_id: str, title: str, url: str, items: list[dict]) -> Manual:
    """Add what a manual says to the model's bill of materials. Also the entry
    point for callers who extract parts with their own tools."""
    manual = Manual(workspace_id=workspace_id, model_id=model_id, title=title, url=url,
                    extracted_count=len(items))
    db.add(manual)
    db.flush()
    existing = db.scalars(select(Part).where(Part.model_id == model_id)).all()
    for item in items:
        cls = item.get("class_slug") if item.get("class_slug") in CLASSES else None
        name = (item.get("name") or "").strip()[:200]
        if not name:
            continue
        number = (item.get("part_number") or "").strip() or None
        part = next((p for p in existing if (number and key(p.oem_part_number) == key(number))
                     or key(p.name) == key(name) or (cls and p.class_slug == cls and not p.oem_part_number
                                                     and not number)), None)
        if not part:
            part = Part(model_id=model_id, class_slug=cls, name=name, quantity=item.get("quantity") or 1)
            db.add(part)
            db.flush()
            existing.append(part)
        if number and not part.oem_part_number:
            part.oem_part_number = number
        db.add(Evidence(part_id=part.id, workspace_id=workspace_id, method="manual", verdict="present",
                        manual_id=manual.id, page=str(item.get("page") or "")))
    db.commit()
    return manual
