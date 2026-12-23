# routers/parts.py — break devices down into parts.
#
#   router         mounted at /api/parts     the generic library
#     GET  /classes                 part classes (generic part library)
#     GET  /types                   device types with their part/flow counts
#     GET  /types/{slug}            one type: generic BOM + flow diagram
#     GET  /find?q=&part_class=     harvestable parts in other devices
#   device_router  mounted at /api/devices   one device's specific BOM
#     GET    /{id}/parts                    type, generic template, specific parts
#     PUT    /{id}/device-type              set or clear the device type
#     POST   /{id}/parts                    add a part
#     POST   /{id}/parts/from-template      add one line per generic part class
#     PATCH  /{id}/parts/{part_id}          edit a part
#     DELETE /{id}/parts/{part_id}          remove a part
#
# Reading needs a logged-in user. Editing a device's parts needs edit rights on
# the device (routers/devices._can_edit_device) or a technician role in the
# organization that owns or maintains it: they are the ones opening it.
#
# Responses are built by hand from columns (see the header of
# routers/fault_reports.py on why ORM rows are never returned).
#
# /find never names the clinic a donor device sits in: only its region and
# country, plus the engineering organization that maintains it (when that is
# an engineering team), so the seeker knows whom to ask.

from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from config.db_config import get_db
from models.models import (
    Device, DevicePart, DeviceType, DeviceTypeFlow, DeviceTypePart, Organization,
    PartClass, Profile, PART_CONDITIONS,
)
from routers.devices import _can_edit_device
from utils.profile import get_current_profile

router = APIRouter()
device_router = APIRouter()


# ── Serializers ──────────────────────────────────────────────

def _class_dict(pc: PartClass) -> dict:
    return {
        "slug": pc.slug, "name": pc.name, "group": pc.part_group,
        "specs": pc.specs or [], "salvage_value": pc.salvage_value, "safety": pc.safety,
    }


def _part_dict(p: DevicePart) -> dict:
    return {
        "id": str(p.id), "device_id": str(p.device_id), "part_class_slug": p.part_class_slug,
        "subsystem": p.subsystem, "name": p.name, "manufacturer": p.manufacturer,
        "mpn": p.mpn, "oem_part_number": p.oem_part_number, "specs": p.specs,
        "quantity": p.quantity, "condition": p.condition, "harvestable": p.harvestable,
        "notes": p.notes, "created_at": p.created_at.isoformat() if p.created_at else None,
    }


async def _type_detail(db: AsyncSession, slug: str) -> Optional[dict]:
    dt = (await db.execute(select(DeviceType).where(DeviceType.slug == slug))).scalar_one_or_none()
    if not dt:
        return None
    rows = (await db.execute(
        select(DeviceTypePart, PartClass)
        .join(PartClass, PartClass.slug == DeviceTypePart.part_class_slug)
        .where(DeviceTypePart.device_type_slug == slug)
        .order_by(DeviceTypePart.sort)
    )).all()
    flows = (await db.execute(
        select(DeviceTypeFlow).where(DeviceTypeFlow.device_type_slug == slug).order_by(DeviceTypeFlow.sort)
    )).scalars().all()
    return {
        "slug": dt.slug, "name": dt.name, "ifixit_category": dt.ifixit_category,
        "emdn_code": dt.emdn_code, "gmdn_code": dt.gmdn_code,
        "parts": [{
            "part_class": _class_dict(pc), "qty_hint": tp.qty_hint,
            "subsystem": tp.subsystem, "role": tp.role,
        } for tp, pc in rows],
        "flows": [{"from": f.from_node, "to": f.to_node, "kind": f.kind, "label": f.label} for f in flows],
    }


def _can_edit_parts(profile: Profile, device: Device) -> bool:
    if _can_edit_device(profile, device):
        return True
    for org_id in (device.organization_id, device.organization_maintenance_id):
        if org_id and profile.get_role_for_org(org_id) in ("admin", "technician"):
            return True
    return False


async def _device_or_404(db: AsyncSession, device_id: UUID) -> Device:
    device = (await db.execute(select(Device).where(Device.id == device_id))).scalar_one_or_none()
    if not device:
        raise HTTPException(status_code=404, detail="Device not found")
    return device


async def _editable_device(db: AsyncSession, device_id: UUID, profile: Profile) -> Device:
    device = await _device_or_404(db, device_id)
    if not _can_edit_parts(profile, device):
        raise HTTPException(status_code=403, detail="You can't edit this device's parts")
    return device


def _clean(v: Optional[str]) -> Optional[str]:
    v = (v or "").strip()
    return v or None


# ── Library ──────────────────────────────────────────────────

@router.get("/classes")
async def list_part_classes(
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
):
    rows = (await db.execute(select(PartClass).order_by(PartClass.part_group, PartClass.name))).scalars().all()
    return [_class_dict(pc) for pc in rows]


@router.get("/types")
async def list_device_types(
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
):
    types = (await db.execute(select(DeviceType).order_by(DeviceType.name))).scalars().all()
    part_counts = dict((await db.execute(
        select(DeviceTypePart.device_type_slug, func.count()).group_by(DeviceTypePart.device_type_slug)
    )).all())
    flow_counts = dict((await db.execute(
        select(DeviceTypeFlow.device_type_slug, func.count()).group_by(DeviceTypeFlow.device_type_slug)
    )).all())
    device_counts = dict((await db.execute(
        select(Device.device_type_slug, func.count())
        .where(Device.device_type_slug.isnot(None)).group_by(Device.device_type_slug)
    )).all())
    return [{
        "slug": t.slug, "name": t.name, "ifixit_category": t.ifixit_category,
        "part_count": part_counts.get(t.slug, 0), "flow_count": flow_counts.get(t.slug, 0),
        "device_count": device_counts.get(t.slug, 0),
    } for t in types]


@router.get("/types/{slug}")
async def get_device_type(
    slug: str,
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
):
    detail = await _type_detail(db, slug)
    if not detail:
        raise HTTPException(status_code=404, detail="Device type not found")
    return detail


@router.get("/find")
async def find_parts(
    q: Optional[str] = None,
    part_class: Optional[str] = None,
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
):
    """Harvestable parts in registered devices. Exact part-number matches
    (MPN or OEM part number) come first, then name/manufacturer matches."""
    q = _clean(q)
    part_class = _clean(part_class)
    if not q and not part_class:
        return []
    stmt = (
        select(DevicePart, Device)
        .join(Device, Device.id == DevicePart.device_id)
        .where(DevicePart.harvestable.is_(True), DevicePart.condition != "removed")
    )
    if part_class:
        stmt = stmt.where(DevicePart.part_class_slug == part_class)
    if q:
        like = f"%{q.lower()}%"
        stmt = stmt.where(or_(
            func.lower(DevicePart.mpn).like(like),
            func.lower(DevicePart.oem_part_number).like(like),
            func.lower(DevicePart.name).like(like),
            func.lower(DevicePart.manufacturer).like(like),
            func.lower(DevicePart.specs).like(like),
        ))
    rows = (await db.execute(stmt.limit(200))).all()

    org_ids = {d.healthsite_id or d.organization_id for _, d in rows} | \
              {d.organization_maintenance_id for _, d in rows}
    org_ids.discard(None)
    orgs = {}
    if org_ids:
        for o in (await db.execute(select(Organization).where(Organization.id.in_(org_ids)))).scalars():
            orgs[o.id] = o

    ql = (q or "").lower()
    out = []
    for p, d in rows:
        site = orgs.get(d.healthsite_id or d.organization_id)
        maint = orgs.get(d.organization_maintenance_id)
        # Only name an engineering team: a clinic maintaining its own devices
        # would otherwise be named here.
        if maint and (maint.type != "engineering" or (site and maint.id == site.id)):
            maint = None
        exact = bool(ql) and ql in ((p.mpn or "").lower(), (p.oem_part_number or "").lower())
        out.append({
            **_part_dict(p),
            "exact_match": exact,
            "device": {
                "id": str(d.id), "name": d.name, "manufacturer": d.manufacturer,
                "model": d.model, "status": d.status,
                "region": site.region if site else None,
                "country": site.country if site else None,
                "maintained_by": {"id": str(maint.id), "name": maint.name} if maint else None,
            },
        })
    # Donors that are out of service first: their parts are the ones on offer.
    status_rank = {"decommissioned": 0, "fault": 1, "maintenance": 2, "operational": 3}
    out.sort(key=lambda r: (not r["exact_match"], status_rank.get(r["device"]["status"], 4)))
    return out


# ── One device's parts ───────────────────────────────────────

class DeviceTypeSet(BaseModel):
    slug: Optional[str] = None


class PartIn(BaseModel):
    name: Optional[str] = None
    part_class_slug: Optional[str] = None
    subsystem: Optional[str] = None
    manufacturer: Optional[str] = None
    mpn: Optional[str] = None
    oem_part_number: Optional[str] = None
    specs: Optional[str] = None
    quantity: Optional[int] = None
    condition: Optional[str] = None
    harvestable: Optional[bool] = None
    notes: Optional[str] = None


@device_router.get("/{device_id}/parts")
async def get_device_parts(
    device_id: UUID,
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
):
    device = await _device_or_404(db, device_id)
    items = (await db.execute(
        select(DevicePart).where(DevicePart.device_id == device_id).order_by(DevicePart.created_at)
    )).scalars().all()
    template = await _type_detail(db, device.device_type_slug) if device.device_type_slug else None
    return {
        "device": {"id": str(device.id), "name": device.name, "manufacturer": device.manufacturer,
                   "model": device.model, "status": device.status,
                   "device_type_slug": device.device_type_slug},
        "device_type": template,
        "parts": [_part_dict(p) for p in items],
        "can_edit": _can_edit_parts(profile, device),
    }


@device_router.put("/{device_id}/device-type")
async def set_device_type(
    device_id: UUID,
    body: DeviceTypeSet,
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
):
    device = await _editable_device(db, device_id, profile)
    slug = _clean(body.slug)
    if slug and not (await db.execute(select(DeviceType.slug).where(DeviceType.slug == slug))).scalar():
        raise HTTPException(status_code=400, detail="Unknown device type")
    device.device_type_slug = slug
    await db.commit()
    return {"device_type_slug": slug}


async def _check_class(db: AsyncSession, slug: Optional[str]) -> None:
    if slug and not (await db.execute(select(PartClass.slug).where(PartClass.slug == slug))).scalar():
        raise HTTPException(status_code=400, detail="Unknown part class")


def _check_fields(body: PartIn) -> None:
    if body.condition is not None and body.condition not in PART_CONDITIONS:
        raise HTTPException(status_code=400, detail="Invalid condition")
    if body.quantity is not None and body.quantity < 1:
        raise HTTPException(status_code=400, detail="Quantity must be at least 1")


@device_router.post("/{device_id}/parts")
async def add_device_part(
    device_id: UUID,
    body: PartIn,
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
):
    await _editable_device(db, device_id, profile)
    _check_fields(body)
    slug = _clean(body.part_class_slug)
    await _check_class(db, slug)
    name = _clean(body.name)
    if not name and slug:
        name = (await db.execute(select(PartClass.name).where(PartClass.slug == slug))).scalar()
    if not name:
        raise HTTPException(status_code=400, detail="Give the part a name or a part class")
    part = DevicePart(
        device_id=device_id, part_class_slug=slug, subsystem=_clean(body.subsystem), name=name,
        manufacturer=_clean(body.manufacturer), mpn=_clean(body.mpn),
        oem_part_number=_clean(body.oem_part_number), specs=_clean(body.specs),
        quantity=body.quantity or 1, condition=body.condition or "unknown",
        harvestable=bool(body.harvestable), notes=_clean(body.notes), added_by=profile.id,
    )
    db.add(part)
    await db.commit()
    await db.refresh(part)
    return _part_dict(part)


@device_router.post("/{device_id}/parts/from-template")
async def add_parts_from_template(
    device_id: UUID,
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
):
    """Start the specific BOM from the generic one: one line per generic part
    class the device doesn't list yet. The engineer then fills in the real
    manufacturer, part number and specs while opening the device."""
    device = await _editable_device(db, device_id, profile)
    if not device.device_type_slug:
        raise HTTPException(status_code=400, detail="Choose a device type first")
    have = set((await db.execute(
        select(DevicePart.part_class_slug).where(DevicePart.device_id == device_id)
    )).scalars())
    rows = (await db.execute(
        select(DeviceTypePart, PartClass)
        .join(PartClass, PartClass.slug == DeviceTypePart.part_class_slug)
        .where(DeviceTypePart.device_type_slug == device.device_type_slug)
        .order_by(DeviceTypePart.sort)
    )).all()
    added = 0
    for tp, pc in rows:
        if pc.slug in have:
            continue
        have.add(pc.slug)
        db.add(DevicePart(
            device_id=device_id, part_class_slug=pc.slug, subsystem=tp.subsystem,
            name=pc.name, notes=tp.role, added_by=profile.id,
        ))
        added += 1
    await db.commit()
    return {"added": added}


@device_router.patch("/{device_id}/parts/{part_id}")
async def update_device_part(
    device_id: UUID,
    part_id: UUID,
    body: PartIn,
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
):
    await _editable_device(db, device_id, profile)
    part = (await db.execute(
        select(DevicePart).where(DevicePart.id == part_id, DevicePart.device_id == device_id)
    )).scalar_one_or_none()
    if not part:
        raise HTTPException(status_code=404, detail="Part not found")
    _check_fields(body)
    data = body.model_dump(exclude_unset=True)
    if "part_class_slug" in data:
        await _check_class(db, _clean(data["part_class_slug"]))
    for key, val in data.items():
        if key in ("quantity", "harvestable", "condition"):
            if val is not None:
                setattr(part, key, val)
        elif key == "name":
            if _clean(val):
                part.name = _clean(val)
        else:
            setattr(part, key, _clean(val))
    await db.commit()
    await db.refresh(part)
    return _part_dict(part)


@device_router.delete("/{device_id}/parts/{part_id}")
async def delete_device_part(
    device_id: UUID,
    part_id: UUID,
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
):
    await _editable_device(db, device_id, profile)
    part = (await db.execute(
        select(DevicePart).where(DevicePart.id == part_id, DevicePart.device_id == device_id)
    )).scalar_one_or_none()
    if not part:
        raise HTTPException(status_code=404, detail="Part not found")
    await db.delete(part)
    await db.commit()
    return {"ok": True}
