# bom.py — the bill of materials for a model: the generic template of its
# device type, overlaid with everything known about this exact model.
#
# Status of a line, strongest first:
#   confirmed    an engineer saw it in the device
#   absent       engineers looked and it isn't there
#   manual       listed in a manual of this model (with page)
#   suggested    an image model saw it, nobody checked yet
#   generic      only the device type's template says so
from sqlalchemy import or_, select

from app.db import Evidence, Manual, Part, TeardownSession, DeviceModel
from app.library import CLASSES, FAMILIES, TYPES, class_name

ORDER = {"confirmed": 0, "manual": 1, "suggested": 2, "generic": 3, "absent": 4}


def key(text: str) -> str:
    return "".join(ch for ch in (text or "").lower() if ch.isalnum())


def find_or_create_model(db, brand, model, type_slug):
    brand, model = (brand or "").strip(), (model or "").strip()
    if not (key(brand) and key(model)):
        return None
    row = db.scalar(select(DeviceModel).where(
        DeviceModel.brand_key == key(brand), DeviceModel.model_key == key(model),
        DeviceModel.type_slug == type_slug))
    if not row:
        row = DeviceModel(brand=brand, model=model, brand_key=key(brand), model_key=key(model),
                          type_slug=type_slug)
        db.add(row)
        db.flush()
    return row


def status_of(evidence: list) -> str:
    seen = [e for e in evidence if e.method == "engineer"]
    if seen:
        # Each workspace counts once, with its latest answer.
        latest = {}
        for e in sorted(seen, key=lambda e: e.created_at):
            latest[e.workspace_id] = e.verdict
        yes = sum(v == "present" for v in latest.values())
        return "confirmed" if yes >= len(latest) - yes else "absent"
    if any(e.method == "manual" for e in evidence):
        return "manual"
    return "suggested"


def type_frequency(db, type_slug: str) -> dict:
    """Among models of this type that engineers opened, how many had each part
    class: {class: (present, opened)}. This is the measured relevance of the
    template, and it improves with every session."""
    rows = db.execute(
        select(Part.model_id, Part.class_slug, Evidence.verdict)
        .join(Evidence, Evidence.part_id == Part.id)
        .join(DeviceModel, DeviceModel.id == Part.model_id)
        .where(DeviceModel.type_slug == type_slug, Evidence.method == "engineer")
    ).all()
    opened = {m for m, _, _ in rows}
    present = {}
    for model_id, cls, verdict in rows:
        if verdict == "present":
            present.setdefault(cls, set()).add(model_id)
    return {cls: (len(present.get(cls, ())), len(opened)) for cls in {c for _, c, _ in rows}}


def build(db, type_slug: str, model_id: str = None, session_id: str = None) -> dict:
    t = TYPES[type_slug]
    where = []
    if model_id:
        where.append(Part.model_id == model_id)
    if session_id:
        where.append(Part.session_id == session_id)
    parts = db.scalars(select(Part).where(or_(*where)).order_by(Part.created_at)).all() if where else []
    evidence, manuals = {}, {}
    if parts:
        for e in db.scalars(select(Evidence).where(Evidence.part_id.in_([p.id for p in parts]))):
            evidence.setdefault(e.part_id, []).append(e)
        ids = {e.manual_id for es in evidence.values() for e in es if e.manual_id}
        if ids:
            manuals = {m.id: m for m in db.scalars(select(Manual).where(Manual.id.in_(ids)))}
    freq = type_frequency(db, type_slug)
    template = {p["part_class"]: p for p in t["parts"]}

    def line(class_slug, tp, p=None):
        es = evidence.get(p.id, []) if p else []
        seen, opened = freq.get(class_slug, (0, 0))
        cls = CLASSES.get(class_slug, {})
        return {
            "part_id": p.id if p else None,
            "class": class_slug,
            "name": (p.name if p else class_name(class_slug)),
            "family": cls.get("family") or "other",
            "subsystem": (tp or {}).get("subsystem") or cls.get("group") or "other",
            "role": (tp or {}).get("role"),
            "manufacturer": p.manufacturer if p else None,
            "mpn": p.mpn if p else None,
            "oem_part_number": p.oem_part_number if p else None,
            "specs": p.specs if p else None,
            "quantity": p.quantity if p else (tp or {}).get("qty_hint"),
            "harvestable": bool(p and p.harvestable),
            "status": status_of(es) if p else "generic",
            "safety": cls.get("safety") or None,
            "record": cls.get("specs") or [],
            "why": {
                "in_type_template": class_slug in template,
                "template_sources": (tp or {}).get("sources", []),
                "found_in_opened_models": [seen, opened],
                "confirmed_by_workspaces": len({e.workspace_id for e in es
                                                if e.method == "engineer" and e.verdict == "present"}),
                "manual_pages": [{"manual": manuals[e.manual_id].title, "page": e.page,
                                  "url": manuals[e.manual_id].url}
                                 for e in es if e.manual_id in manuals],
                "photos": [e.photo_id for e in es if e.photo_id],
            },
        }

    lines, covered = [], set()
    for p in parts:
        lines.append(line(p.class_slug, template.get(p.class_slug), p))
        covered.add(p.class_slug)
    lines += [line(c, tp) for c, tp in template.items() if c not in covered]
    lines.sort(key=lambda x: (FAMILIES.index(x["family"]), ORDER[x["status"]], x["name"].lower()))

    counted = [x for x in lines if x["status"] != "absent"]
    confirmed = sum(x["status"] == "confirmed" for x in counted)
    return {
        "device_type": {"slug": type_slug, "name": t["name"], "ifixit_category": t.get("ifixit_category"),
                        "validation": t.get("validation", [])},
        "lines": lines,
        "confirmed": confirmed,
        "total": len(counted),
        "flows": t.get("flows", []),
    }
