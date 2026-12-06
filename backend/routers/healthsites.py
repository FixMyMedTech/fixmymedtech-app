# routers/healthsites.py
# Healthsites live in the SAME table as organizations: an organization row IS a
# facility/site. This router manages the healthsites.io-specific parts:
#   - manual creation of a site  (source = 'app', creator becomes admin member)
#   - bulk import from healthsites.io (source = 'healthsites.io')
#   - edits / deletion of site rows
#
# The healthsites.io API key lives in .env as HEALTHSITES_API_KEY.

import asyncio
import math
import uuid
import os
import time
import unicodedata
import uuid as _uuid

import httpx
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import func, select, tuple_
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional

from config.db_config import get_db
from models.models import Device, Organization, OrgInvitation, OrgUser, Profile
from utils.invitations import (
    InvitationError, deliver_org_invitation, invitation_email_job, stage_org_invitation,
)
from utils.profile import get_current_profile

router = APIRouter()

HEALTHSITES_API_URL = "https://healthsites.io/api/v3/facilities/"
DEFAULT_IMPORT_RADIUS_KM = 2.0
MAX_IMPORT_RADIUS_KM = 50.0
# Nearby search widens through these rings (km) up to the chosen distance and
# stops at the first one that holds enough facilities. healthsites.io returns
# 100 facilities a page in no particular order, so one page of a wide box is
# not the nearest ones; a small, fully read ring is.
NEARBY_RINGS_KM = (1, 2, 5, 10, 25, 50)
HEALTHSITES_PAGE_SIZE = 100
MAX_PAGES_PER_RING = 3
# The whole nearby search must answer well inside the 30 s the public proxy
# waits for a page: past this budget it stops widening and returns the last
# ring it finished.
NEARBY_TIME_BUDGET_S = 18
MAX_IMPORT_RESULTS = 40
IMPORT_TYPES = ("hospital", "clinic", "health_centre", "lab", "engineering")
FACILITY_TYPES = ("hospital", "clinic", "health_centre", "lab")
NON_ADMIN_ROLES = ("technician", "clinical_staff", "engineering_staff")
MIN_NAME_QUERY = 2
MAX_NAME_RESULTS = 20

# healthsites.io subtype -> platform organization type
SUBTYPE_ALIASES = {
    "health_center": "health_centre",
    "doctors": "clinic",
    "doctoc": "clinic",
    "dentist": "clinic",
    "pharmacy": "clinic",
    "drugstore": "clinic",
    "laboratory": "lab",
}


def _bbox(lat: float, lng: float, radius_km: float) -> str:
    dlat = radius_km / 111.32
    dlng = radius_km / (111.32 * max(math.cos(math.radians(lat)), 0.01))
    return f"{lng - dlng},{lat - dlat},{lng + dlng},{lat + dlat}"


def _haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Great-circle distance in km between two WGS84 points."""
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def _pick(props: dict, *keys) -> str:
    """First non-empty string value among the given key candidates."""
    for k in keys:
        v = props.get(k)
        if v:
            return str(v).strip()
    return ""


NOMINATIM_URL = "https://nominatim.openstreetmap.org"
NOMINATIM_HEADERS = {"User-Agent": "fixmymedtech/1.0 (https://fixmymedtech.com)"}
_nominatim_lock = asyncio.Lock()
_nominatim_last = 0.0


async def _nominatim_get(path: str, params: dict, timeout: float = 10):
    """GET a Nominatim endpoint, at most one request per second per process
    (the public server's usage policy). Raises on HTTP errors."""
    global _nominatim_last
    async with _nominatim_lock:
        wait = 1.0 - (time.monotonic() - _nominatim_last)
        if wait > 0:
            await asyncio.sleep(wait)
        try:
            async with httpx.AsyncClient(timeout=timeout) as c:
                resp = await c.get(f"{NOMINATIM_URL}/{path}", params=params,
                                   headers=NOMINATIM_HEADERS)
                resp.raise_for_status()
                return resp.json()
        finally:
            _nominatim_last = time.monotonic()


async def _reverse_geocode(lat: float, lng: float) -> dict:
    """Reverse-geocode a point via Nominatim (free, no key). Returns
    {country, region, city} strings. Used as fallback when OSM tags are
    missing country/region/address."""
    try:
        data = await _nominatim_get("reverse", {"format": "jsonv2", "lat": lat, "lon": lng})
        addr = data.get("address") or {}
        country = addr.get("country_code", "").upper() or addr.get("country", "")
        region = (addr.get("state") or addr.get("region")
                  or addr.get("province") or "")
        city = (addr.get("city") or addr.get("town") or addr.get("village")
                or addr.get("hamlet") or addr.get("suburb") or "")
        return {"country": country, "region": region, "city": city}
    except Exception:
        return {"country": "", "region": "", "city": ""}


def _extract_address(props: dict) -> str:
    parts = []
    number = _pick(props, "addr_housenumber")
    street = _pick(props, "addr_street")
    if number and street:
        parts.append(f"{number} {street}")
    elif street:
        parts.append(street)
    locality = _pick(props, "addr_city", "addr_town", "addr_village", "addr_hamlet",
                     "addr_suburb", "addr_district", "addr_place")
    if locality:
        parts.append(locality)
    postcode = _pick(props, "addr_postcode")
    if postcode:
        parts.append(postcode)
    if parts:
        return ", ".join(parts)
    return _pick(props, "address", "full_address", "addr_full")


def _extract(item: dict) -> dict | None:
    if not isinstance(item, dict):
        return None
    props = item.get("attributes") or item.get("properties") or {}
    name = str(props.get("name") or item.get("name") or "").strip()
    if not name:
        return None

    lat = lng = None
    centroid = item.get("centroid") or item.get("geometry") or {}
    if isinstance(centroid, dict):
        coords = centroid.get("coordinates")
        if isinstance(coords, (list, tuple)) and len(coords) >= 2:
            try:
                lng, lat = float(coords[0]), float(coords[1])
            except (TypeError, ValueError):
                lat = lng = None
    if lat is None or lng is None:
        try:
            lat = float(item.get("lat") or props.get("lat"))
            lng = float(item.get("lon") or item.get("lng") or props.get("lon") or props.get("lng"))
        except (TypeError, ValueError):
            lat = lng = None
    if lat is None or lng is None:
        return None

    osm_id = item.get("osm_id") or props.get("osm_id")
    osm_type = item.get("osm_type") or props.get("osm_type") or "node"
    if not osm_id:
        return None

    subtype = str(props.get("amenity") or item.get("amenity")
                  or props.get("healthcare") or item.get("healthcare")
                  or props.get("health_amenity_type") or item.get("health_amenity_type") or "").strip()
    org_type = SUBTYPE_ALIASES.get(subtype, subtype)
    if org_type not in IMPORT_TYPES:
        org_type = "clinic"

    country = _pick(props, "is_in:country", "addr:country", "country", "country_code") or str(item.get("country") or "")
    region = _pick(props, "is_in:state", "is_in:province", "is_in:region",
                   "state", "province", "addr:state")
    address = _extract_address(props)

    return {
        "osm_id": str(osm_id),
        "osm_type": str(osm_type),
        "name": name,
        "lat": lat,
        "lng": lng,
        "country": country,
        "region": region,
        "address": address,
        "type": org_type,
    }


def _org_dict(o: Organization) -> dict:
    return {
        "id": str(o.id),
        "name": o.name,
        "country": o.country,
        "region": o.region,
        "address": o.address,
        "type": o.type,
        "contact_email": o.contact_email,
        "osm_id": o.osm_id,
        "osm_type": o.osm_type,
        "latitude": o.latitude,
        "longitude": o.longitude,
        "source": o.source,
    }


def _coords(lat, lng):
    """(lat, lng) if both are valid WGS84 values, else (None, None)."""
    try:
        lat, lng = float(lat), float(lng)
    except (TypeError, ValueError):
        return None, None
    if -90 <= lat <= 90 and -180 <= lng <= 180 and (lat or lng):
        return lat, lng
    return None, None


# ── schemas ─────────────────────────────────────────────────

class HealthsiteCreate(BaseModel):
    name: str
    contact_email: Optional[str] = ""
    country: Optional[str] = ""
    region: Optional[str] = ""
    address: Optional[str] = ""
    type: Optional[str] = "clinic"
    # GPS position, captured by the browser when the facility is created.
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    # Optional: invite this person to administer the new site. They must accept.
    admin_email: Optional[EmailStr] = None
    # The creator's own role. Ignored (forced to admin) when nobody is invited,
    # so a new site always has an admin; must not be admin when inviting one.
    creator_role: Optional[str] = None
    # Create even if a site with the same name already exists in that country.
    confirm_new: bool = False


class HealthsiteUpdate(BaseModel):
    name: Optional[str] = None
    country: Optional[str] = None
    region: Optional[str] = None
    address: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None


class SearchBody(BaseModel):
    # Search by name, by location, or both (name then filters the nearby results).
    name: Optional[str] = None
    lat: Optional[float] = None
    lng: Optional[float] = None
    radius_km: float = Field(default=DEFAULT_IMPORT_RADIUS_KM, gt=0, le=MAX_IMPORT_RADIUS_KM)


class FacilityCandidate(BaseModel):
    osm_id: str
    osm_type: str
    name: str
    country: Optional[str] = ""
    region: Optional[str] = ""
    address: Optional[str] = ""
    type: Optional[str] = "clinic"
    lat: Optional[float] = None
    lng: Optional[float] = None


class ImportBody(BaseModel):
    facility: FacilityCandidate
    role: Optional[str] = None
    # Optional: invite this person to administer the imported site.
    admin_email: Optional[EmailStr] = None


# ── manual creation (source='app', creator becomes admin) ─────

@router.post("/")
async def create_healthsite(
    body: HealthsiteCreate,
    background_tasks: BackgroundTasks,
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
):
    if body.type not in IMPORT_TYPES:
        raise HTTPException(status_code=400, detail="Invalid site type")
    name = body.name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="Name is required")
    country = (body.country or "").strip()
    admin_email = str(body.admin_email).strip().lower() if body.admin_email else ""

    if admin_email:
        creator_role = (body.creator_role or "technician").strip().lower()
        if creator_role not in NON_ADMIN_ROLES:
            raise HTTPException(
                status_code=400,
                detail="When you invite an administrator, choose another role for yourself",
            )
    else:
        creator_role = "admin"

    if not body.confirm_new:
        dup = await _same_name_site(db, name, country)
        if dup:
            raise HTTPException(status_code=409, detail={
                "message": "A facility with this name already exists",
                "existing_org_id": str(dup.id),
                "existing_name": dup.name,
            })

    org = Organization(
        name=name,
        contact_email=(body.contact_email or admin_email or "").strip(),
        country=country,
        region=(body.region or "").strip(),
        address=(body.address or "").strip(),
        type=body.type,
        latitude=_coords(body.latitude, body.longitude)[0],
        longitude=_coords(body.latitude, body.longitude)[1],
        source="app",
    )
    db.add(org)
    await db.flush()

    db.add(OrgUser(
        profile_id=profile.id,
        organization_id=org.id,
        role=creator_role,
    ))
    staged = await _stage_admin_invite(db, org, admin_email, profile)
    await db.commit()
    await db.refresh(org)

    out = _org_dict(org)
    out["role"] = creator_role
    out.update(_invite_result(staged, background_tasks))
    return out


async def _same_name_site(db: AsyncSession, name: str, country: str):
    """An existing site with the same name (case-insensitive) in the same
    country, or anywhere when no country is given."""
    stmt = select(Organization).where(func.lower(Organization.name) == name.lower())
    if country:
        stmt = stmt.where(func.lower(Organization.country) == country.lower())
    return (await db.execute(stmt.limit(1))).scalar_one_or_none()


async def orgs_with_admin(db: AsyncSession, org_ids) -> set:
    """Of `org_ids`, those that have an administrator on the platform, or a
    pending invitation for one. The others cannot approve join requests."""
    ids = {uuid.UUID(str(i)) for i in org_ids if i}
    if not ids:
        return set()
    admins = await db.execute(select(OrgUser.organization_id).where(
        OrgUser.organization_id.in_(ids), OrgUser.role == "admin"))
    invited = await db.execute(select(OrgInvitation.organization_id).where(
        OrgInvitation.organization_id.in_(ids), OrgInvitation.role == "admin",
        OrgInvitation.status == "pending"))
    return {str(i) for i in admins.scalars().all()} | {str(i) for i in invited.scalars().all()}


async def _stage_admin_invite(db: AsyncSession, org: Organization, admin_email: str, profile: Profile):
    """Stage an admin invitation (no commit). Rolls back and raises an HTTP
    error if it cannot be staged, so the site is not created without it."""
    if not admin_email:
        return None
    try:
        return await stage_org_invitation(db, org, admin_email, profile, role="admin")
    except InvitationError as e:
        await db.rollback()
        raise HTTPException(status_code=e.status, detail=e.detail)


def _invite_result(staged, background_tasks: BackgroundTasks) -> dict:
    """Queue the invitation email (after the response) and describe it."""
    if not staged:
        return {"invited": None}
    background_tasks.add_task(deliver_org_invitation, invitation_email_job(staged))
    return {
        "invited": staged["email"],
        "invited_new_account": staged["created_user"],
    }


# ── search healthsites.io (returns candidates) ──────────────

def _fold(text: str) -> str:
    """Lower-case and strip accents, so "clinica" matches "Clínica"."""
    norm = unicodedata.normalize("NFKD", text or "")
    return "".join(ch for ch in norm if not unicodedata.combining(ch)).casefold().strip()


def _like_escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


async def _search_registered_by_name(db: AsyncSession, name: str) -> list[dict]:
    """Facilities already registered on the platform whose name contains `name`.

    Returned in the same shape as healthsites.io candidates, flagged as
    already imported so the dialog offers to join them instead of duplicating.
    """
    pattern = f"%{_like_escape(name.strip())}%"
    stmt = (
        select(Organization)
        .where(
            Organization.name.ilike(pattern, escape="\\"),
            Organization.type.in_(FACILITY_TYPES),
        )
        .order_by(
            # Names that start with the query first, then alphabetical.
            (~Organization.name.ilike(f"{_like_escape(name.strip())}%", escape="\\")),
            Organization.name,
        )
        .limit(MAX_NAME_RESULTS)
    )
    rows = (await db.execute(stmt)).scalars().all()
    return [
        {
            "osm_id": o.osm_id or "",
            "osm_type": o.osm_type or "",
            "name": o.name,
            "country": o.country or "",
            "region": o.region or "",
            "address": o.address or "",
            "type": o.type,
            "lat": o.latitude,
            "lng": o.longitude,
            "already_imported": True,
            "existing_org_id": str(o.id),
            "registered": True,
        }
        for o in rows
    ]


# OSM health facility tags -> platform organization type. healthsites.io is
# built from the same OpenStreetMap data, so these results carry the same
# (osm_type, osm_id) and import exactly like healthsites.io candidates.
OSM_HEALTH_TYPES = {
    "hospital": "hospital",
    "clinic": "clinic",
    "doctors": "clinic",
    "dentist": "clinic",
    "health_centre": "health_centre",
    "centre": "health_centre",
    "laboratory": "lab",
}


def _nominatim_facility(item: dict) -> dict | None:
    """A Nominatim search hit as a facility candidate, or None if it is not
    a health facility (villages, bus stops and pharmacies are skipped)."""
    category, kind = item.get("category"), item.get("type")
    extratags = item.get("extratags") or {}
    if category in ("amenity", "healthcare") and kind in OSM_HEALTH_TYPES:
        org_type = OSM_HEALTH_TYPES[kind]
    elif extratags.get("healthcare") in OSM_HEALTH_TYPES:
        org_type = OSM_HEALTH_TYPES[extratags["healthcare"]]
    else:
        return None

    name = (item.get("name") or "").strip()
    osm_type, osm_id = item.get("osm_type"), item.get("osm_id")
    if not name or osm_type not in ("node", "way", "relation") or not osm_id:
        return None
    try:
        lat, lng = float(item["lat"]), float(item["lon"])
    except (KeyError, TypeError, ValueError):
        lat = lng = None

    addr = item.get("address") or {}
    place = (addr.get("city") or addr.get("town") or addr.get("village")
             or addr.get("suburb") or addr.get("hamlet") or "")
    street = " ".join(p for p in (addr.get("road"), addr.get("house_number")) if p)
    return {
        "osm_id": str(osm_id),
        "osm_type": osm_type,
        "name": name,
        "country": addr.get("country") or "",
        "region": addr.get("state") or addr.get("region") or addr.get("province") or "",
        "address": ", ".join(p for p in (street, place) if p),
        "type": org_type,
        "lat": lat,
        "lng": lng,
    }


async def _search_osm_by_name(name: str) -> list[dict]:
    """OpenStreetMap health facilities whose name matches, via Nominatim.

    healthsites.io has no name search (its API filters only by country,
    bounding box and dates), so name-only searches go to OSM directly.
    Returns [] if Nominatim is unavailable.
    """
    try:
        data = await _nominatim_get("search", {
            "q": name,
            "format": "jsonv2",
            "layer": "poi",          # facilities, not villages or streets
            "addressdetails": 1,
            "extratags": 1,
            "accept-language": "en",
            "limit": 40,
        }, timeout=3.5)  # the frontend waits 5 s for the whole API call
    except Exception:
        return []
    results, seen = [], set()
    for item in data if isinstance(data, list) else []:
        fac = _nominatim_facility(item)
        if fac and (fac["osm_type"], fac["osm_id"]) not in seen:
            seen.add((fac["osm_type"], fac["osm_id"]))
            results.append(fac)
    return results


async def _mark_imported(db: AsyncSession, results: list[dict]) -> None:
    """Flag candidates already imported (same OSM id) with their org id."""
    existing = {}
    for i in range(0, len(results), 50):
        pairs = [(f["osm_id"], f["osm_type"]) for f in results[i:i + 50]]
        stmt = select(Organization.id, Organization.osm_id, Organization.osm_type).where(
            tuple_(Organization.osm_id, Organization.osm_type).in_(pairs)
        )
        for org_id, osm_id, osm_type in (await db.execute(stmt)).all():
            existing[(osm_id, osm_type)] = str(org_id)
    for fac in results:
        org_id = existing.get((fac["osm_id"], fac["osm_type"]))
        fac["already_imported"] = org_id is not None
        if org_id:
            # Lets the user join the existing org instead of re-importing.
            fac["existing_org_id"] = org_id


@router.post("/search")
async def search_healthsites(
    body: SearchBody,
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
):
    """Find facilities by name, by location, or both.

    - name only: facilities already registered on the platform, then
      OpenStreetMap health facilities with that name (healthsites.io's own
      data source; its API cannot search by name).
    - location: healthsites.io facilities around the point (needs the API
      key). With a name as well, they are filtered by that name.
    Facilities registered on the platform are always listed first.
    """
    name = (body.name or "").strip()
    has_point = body.lat is not None and body.lng is not None and (body.lat or body.lng)
    if len(name) < MIN_NAME_QUERY and not has_point:
        raise HTTPException(
            status_code=400,
            detail=f"Type at least {MIN_NAME_QUERY} letters of the name, or give a location",
        )

    registered = await _search_registered_by_name(db, name) if len(name) >= MIN_NAME_QUERY else []
    if has_point:
        nearby = await _search_healthsites_nearby(db, body.lat, body.lng, body.radius_km,
                                                  required=not registered, name=name)
    else:
        nearby = await _search_osm_by_name(name)
        if nearby:
            await _mark_imported(db, nearby)

    if has_point:
        for f in registered:
            if f["lat"] is not None and f["lng"] is not None:
                f["distance_km"] = round(_haversine_km(body.lat, body.lng, f["lat"], f["lng"]), 2)
        # Registered facilities with a known position: nearest first.
        registered.sort(key=lambda f: f.get("distance_km", float("inf")))

    # Registered facilities: does one have an administrator to approve a join?
    with_admin = await orgs_with_admin(
        db, [f.get("existing_org_id") for f in registered + nearby])
    for f in registered + nearby:
        if f.get("existing_org_id"):
            f["has_admin"] = f["existing_org_id"] in with_admin

    seen_orgs = {f["existing_org_id"] for f in registered}
    combined = registered + [
        f for f in nearby if not f.get("existing_org_id") or f["existing_org_id"] not in seen_orgs
    ]
    return {"facilities": combined[:MAX_IMPORT_RESULTS]}


async def _search_healthsites_nearby(db: AsyncSession, clat: float, clng: float,
                                     radius_km: float, *, required: bool,
                                     name: str = "") -> list[dict]:
    """healthsites.io facilities around a point, nearest first.

    Searches growing rings (NEARBY_RINGS_KM) up to `radius_km`, reading every
    page of each ring, and stops at the first ring holding MAX_IMPORT_RESULTS
    facilities (matching `name`, if given): those are then the nearest ones.
    In a city that is the 1 km ring; in the countryside it widens to the
    chosen distance.

    When `required` is False (there are already name matches to show), a
    missing API key or a failing healthsites.io returns [] instead of an error.
    """
    api_key = os.getenv("HEALTHSITES_API_KEY")
    if not api_key:
        if not required:
            return []
        raise HTTPException(status_code=503, detail="No healthsites.io API key configured on the server")

    needle = _fold(name) if name else ""
    rings = [r for r in NEARBY_RINGS_KM if r < radius_km] + [radius_km]

    def distance(f):
        return _haversine_km(clat, clng, f["lat"] or clat, f["lng"] or clng)

    results = []
    started = time.monotonic()
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            for i, ring in enumerate(rings):
                if i and time.monotonic() - started > NEARBY_TIME_BUDGET_S:
                    break
                raw = []
                for page in range(1, MAX_PAGES_PER_RING + 1):
                    resp = await client.get(HEALTHSITES_API_URL, params={
                        "api-key": api_key,
                        "page": str(page),
                        "extent": _bbox(clat, clng, ring),
                        "tag-format": "osm",
                        "output": "json",
                    })
                    resp.raise_for_status()
                    data = resp.json()
                    items = data if isinstance(data, list) else (
                        data.get("results") or data.get("features") or data.get("facilities") or []
                    )
                    raw.extend(items)
                    if len(items) < HEALTHSITES_PAGE_SIZE:
                        break
                complete = len(raw) < HEALTHSITES_PAGE_SIZE * MAX_PAGES_PER_RING

                # extract candidates from ALL raw items (API returns pharmacies
                # first; truncating here would hide hospitals), dedupe by
                # (osm_id, osm_type), keep those inside the ring's circle
                results, seen = [], set()
                for item in raw:
                    fac = _extract(item)
                    if not fac:
                        continue
                    key = (fac["osm_id"], fac["osm_type"])
                    if key in seen:
                        continue
                    seen.add(key)
                    if distance(fac) > ring:
                        continue
                    if needle and needle not in _fold(fac.get("name", "")):
                        continue
                    results.append(fac)
                # Enough nearby, or the ring is too dense to read whole (a wider
                # one would be even less complete): stop here.
                if len(results) >= MAX_IMPORT_RESULTS or not complete:
                    break
    except Exception as e:
        if not required:
            return []
        raise HTTPException(status_code=502, detail=f"healthsites.io request failed: {e}")

    if results:
        await _mark_imported(db, results)

    # nearest first
    results.sort(key=distance)
    for f in results:
        f["distance_km"] = round(distance(f), 2)

    # fill missing country/region/address from reverse-geocoding the search center
    if results and any(not f.get("country") or not f.get("region") or not f.get("address")
                       for f in results):
        geo = await _reverse_geocode(clat, clng)
        if geo["country"] or geo["region"] or geo["city"]:
            for f in results:
                if not f.get("country") and geo["country"]:
                    f["country"] = geo["country"]
                if not f.get("region") and geo["region"]:
                    f["region"] = geo["region"]
                if not f.get("address") and geo["city"]:
                    f["address"] = geo["city"]

    return results


# ── import a selected facility (source='healthsites.io') ─────

@router.post("/import")
async def import_healthsite(
    body: ImportBody,
    background_tasks: BackgroundTasks,
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
):
    """Import a single facility from healthsites.io as a new organization."""
    fac = body.facility
    if not fac.osm_id or not fac.osm_type:
        raise HTTPException(status_code=400, detail="osm_id and osm_type are required")

    exists = await db.execute(
        select(Organization).where(
            Organization.osm_id == fac.osm_id,
            Organization.osm_type == fac.osm_type,
        )
    )
    if exists.scalar_one_or_none():
        return {"added": 0, "skipped": 1, "message": "Already imported"}

    org = Organization(
        name=fac.name.strip(),
        country=(fac.country or "").strip(),
        region=(fac.region or "").strip(),
        address=(fac.address or "").strip(),
        type=fac.type or "clinic",
        osm_id=fac.osm_id,
        osm_type=fac.osm_type,
        latitude=_coords(fac.lat, fac.lng)[0],
        longitude=_coords(fac.lat, fac.lng)[1],
        source="healthsites.io",
    )
    db.add(org)
    admin_email = str(body.admin_email).strip().lower() if body.admin_email else ""
    creator_role = (body.role or "admin").strip().lower()
    if creator_role not in ("admin", "technician", "clinical_staff", "engineering_staff"):
        creator_role = "admin"
    if admin_email and creator_role == "admin":
        raise HTTPException(
            status_code=400,
            detail="When you invite an administrator, choose another role for yourself",
        )
    try:
        await db.flush()
        db.add(OrgUser(
            profile_id=profile.id,
            organization_id=org.id,
            role=creator_role,
        ))
        staged = await _stage_admin_invite(db, org, admin_email, profile)
        await db.commit()
    except HTTPException:
        raise
    except Exception as exc:
        await db.rollback()
        if "uq_organizations_osm" in str(exc):
            raise HTTPException(status_code=409, detail="This facility was already imported (duplicate OSM id)")
        raise
    await db.refresh(org)
    out = {"added": 1, "skipped": 0, "id": str(org.id), "name": org.name, "role": creator_role}
    out.update(_invite_result(staged, background_tasks))
    return out


# ── edit / delete ────────────────────────────────────────────

@router.patch("/{org_id}")
async def update_healthsite(
    org_id: _uuid.UUID,
    body: HealthsiteUpdate,
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Organization).where(Organization.id == org_id))
    org = result.scalar_one_or_none()
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found")
    role = profile.get_role_for_org(org_id)
    if role != "admin":
        raise HTTPException(status_code=403, detail="Only org admins can manage healthsites")
    if body.name is not None:
        org.name = body.name
    if body.country is not None:
        org.country = body.country
    if body.region is not None:
        org.region = body.region
    if body.address is not None:
        org.address = body.address
    if body.latitude is not None and body.longitude is not None:
        lat, lng = _coords(body.latitude, body.longitude)
        if lat is None:
            raise HTTPException(status_code=400, detail="Invalid coordinates")
        org.latitude, org.longitude = lat, lng
    await db.commit()
    await db.refresh(org)
    return _org_dict(org)


@router.delete("/{org_id}")
async def delete_healthsite(
    org_id: _uuid.UUID,
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Organization).where(Organization.id == org_id))
    org = result.scalar_one_or_none()
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found")
    role = profile.get_role_for_org(org_id)
    if role != "admin":
        raise HTTPException(status_code=403, detail="Only org admins can manage healthsites")
    if org.source != "healthsites.io":
        raise HTTPException(status_code=400, detail="Only imported healthsites can be deleted from here")

    members = await db.execute(select(OrgUser).where(OrgUser.organization_id == org_id))
    if members.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="This healthsite has members and cannot be deleted")
    devices = await db.execute(select(Device.id).where(Device.organization_id == org_id))
    if devices.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="This healthsite has devices and cannot be deleted")

    await db.delete(org)
    await db.commit()
    return {"message": "Healthsite deleted"}
