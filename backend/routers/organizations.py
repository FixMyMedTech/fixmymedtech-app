# routers/organizations.py

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel, EmailStr
from typing import Optional
from sqlalchemy import select, or_, func, delete
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from utils.profile import get_current_profile
from config.db_config import get_db
from models.models import Organization, Profile, OrgUser, OrgJoinRequest, OrgInvitation, User, Device
from utils.invitations import (
    InvitationError, deliver_org_invitation, find_or_create_user, invitation_email_job,
    password_setup_token, stage_org_invitation,
)
from routers.healthsites import _coords, _haversine_km, orgs_with_admin

router = APIRouter()

VALID_MEMBER_ROLES = ("admin", "technician", "clinical_staff", "engineering_staff")


class OrgUpdate(BaseModel):
    name: Optional[str] = None
    type: Optional[str] = None
    country: Optional[str] = None
    region: Optional[str] = None
    address: Optional[str] = None
    contact_email: Optional[str] = None
    # GPS position, both or neither. Lets a maintenance team be found nearby.
    latitude: Optional[float] = None
    longitude: Optional[float] = None


class MemberRoleUpdate(BaseModel):
    role: str


class MemberAdd(BaseModel):
    profile_id: str
    role: str = "technician"


class MemberInvite(BaseModel):
    email: EmailStr
    role: str = "technician"


class OrgJoin(BaseModel):
    org_id: str
    role: str = "technician"
    # Optional, encouraged when the organization has no administrator yet:
    # this person is invited to administer it (and can then approve requests).
    admin_email: Optional[EmailStr] = None


@router.get("/")
async def list_organizations(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Organization).order_by(Organization.name))
    orgs = result.scalars().all()
    # Hand-built payload: returning the ORM objects directly makes FastAPI's
    # jsonable_encoder walk Organization.org_users -> OrgUser.profile ->
    # Profile.org_memberships, which lazy-loads on an async session and 500s.
    return [
        {
            "id": str(o.id),
            "name": o.name,
            "country": o.country,
            "region": o.region,
            "address": o.address,
            "latitude": o.latitude,
            "longitude": o.longitude,
            "type": o.type,
            "contact_email": o.contact_email,
            "osm_id": o.osm_id,
            "osm_type": o.osm_type,
            "source": o.source,
        }
        for o in orgs
    ]


MAINTENANCE_SEARCH_MAX_KM = 500
MAINTENANCE_SEARCH_LIMIT = 30


@router.get("/maintenance_teams")
async def search_maintenance_teams(
    q: Optional[str] = None,
    lat: Optional[float] = None,
    lng: Optional[float] = None,
    radius_km: float = 50,
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
):
    """Engineering organizations that can maintain a device, found by name,
    by distance from a point, or both (the name then filters the nearby ones).

    Nearby search only sees teams whose admin has set the team's location;
    the closest come first, each with its distance."""
    name = (q or "").strip()
    lat, lng = _coords(lat, lng)
    if not name and lat is None:
        raise HTTPException(status_code=400, detail="Give a name or a location")
    radius_km = min(max(radius_km, 1), MAINTENANCE_SEARCH_MAX_KM)

    query = select(Organization).where(Organization.type == "engineering")
    if name:
        query = query.where(Organization.name.ilike(f"%{name}%"))
    if lat is not None:
        query = query.where(Organization.latitude.is_not(None),
                            Organization.longitude.is_not(None))
    orgs = (await db.execute(query.order_by(Organization.name))).scalars().all()

    results = []
    for o in orgs:
        distance = None
        if lat is not None:
            distance = _haversine_km(lat, lng, o.latitude, o.longitude)
            if distance > radius_km:
                continue
        results.append({
            "id": str(o.id),
            "name": o.name,
            "country": o.country,
            "region": o.region,
            "distance_km": round(distance, 1) if distance is not None else None,
        })
    if lat is not None:
        results.sort(key=lambda r: r["distance_km"])
    return results[:MAINTENANCE_SEARCH_LIMIT]


@router.get("/my_organizations")
async def get_my_organizations(
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Organization)
        .join(OrgUser, OrgUser.organization_id == Organization.id)
        .where(OrgUser.profile_id == profile.id)
        .order_by(Organization.name)
    )
    orgs = result.scalars().all()
    if not orgs:
        raise HTTPException(status_code=403, detail="No organizations found")
    device_org_ids = set((await db.execute(
        select(Device.organization_id).where(or_(
            Device.organization_id.in_([o.id for o in orgs]),
            Device.organization_maintenance_id.in_([o.id for o in orgs]),
            Device.healthsite_id.in_([o.id for o in orgs]),
        ))
    )).scalars().all())
    return [
        {
            "id": str(o.id),
            "name": o.name,
            "country": o.country,
            "region": o.region,
            "address": o.address,
            "latitude": o.latitude,
            "longitude": o.longitude,
            "type": o.type,
            "contact_email": o.contact_email,
            "osm_id": o.osm_id,
            "osm_type": o.osm_type,
            "source": o.source,
            "role": profile.get_role_for_org(o.id),
            "has_devices": o.id in device_org_ids,
        }
        for o in orgs
    ]


@router.post("/join")
async def join_organization(
    body: OrgJoin,
    background_tasks: BackgroundTasks,
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
):
    """Request membership of an organization found in the healthsites.io search.

    Affiliation is self-declared, so this only records a request: an existing
    admin of that organization must approve it before membership is granted.
    """
    import uuid as _uuid
    try:
        org_uuid = _uuid.UUID(body.org_id)
    except (ValueError, TypeError):
        raise HTTPException(status_code=400, detail="Invalid organization id")

    role = (body.role or "technician").strip().lower()
    if role not in ("technician", "clinical_staff", "engineering_staff"):
        raise HTTPException(
            status_code=400,
            detail="Invalid role. Joining cannot request admin.",
        )

    org = await db.get(Organization, org_uuid)
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found")

    if profile.get_role_for_org(org_uuid):
        raise HTTPException(
            status_code=409, detail="You are already a member of this organization"
        )

    existing = await db.execute(
        select(OrgJoinRequest).where(
            OrgJoinRequest.organization_id == org_uuid,
            OrgJoinRequest.profile_id == profile.id,
        )
    )
    request = existing.scalar_one_or_none()
    if request and request.status == "pending":
        raise HTTPException(
            status_code=409, detail="You already have a pending request for this organization"
        )
    # With no administrator, nobody can approve the request yet: if an email
    # was given, invite that person to administer the organization.
    staged = None
    admin_email = str(body.admin_email).strip().lower() if body.admin_email else ""
    if admin_email and str(org_uuid) not in await orgs_with_admin(db, [org_uuid]):
        try:
            staged = await stage_org_invitation(db, org, admin_email, profile, role="admin")
        except InvitationError as e:
            await db.rollback()
            raise HTTPException(status_code=e.status, detail=e.detail)

    if request:
        # Previously rejected: reopen it rather than stacking history rows.
        request.role = role
        request.status = "pending"
        request.reviewed_at = None
    else:
        db.add(OrgJoinRequest(
            organization_id=org_uuid,
            profile_id=profile.id,
            role=role,
            status="pending",
        ))
    await db.commit()
    out = {"requested": 1, "name": org.name, "role": role, "status": "pending", "invited": None}
    if staged:
        background_tasks.add_task(deliver_org_invitation, invitation_email_job(staged))
        out["invited"] = staged["email"]
    return out


@router.get("/my_join_requests")
async def my_join_requests(
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
):
    """The caller's own pending join requests, for status display and for
    choosing an org when registering a device before approval."""
    result = await db.execute(
        select(OrgJoinRequest, Organization)
        .join(Organization, Organization.id == OrgJoinRequest.organization_id)
        .where(
            OrgJoinRequest.profile_id == profile.id,
            OrgJoinRequest.status == "pending",
        )
        .order_by(OrgJoinRequest.created_at)
    )
    return [
        {
            "id": str(req.id),
            "organization_id": str(req.organization_id),
            "organization_name": org.name,
            "source": org.source or "app",
            "role": req.role,
            "status": req.status,
            "created_at": req.created_at.isoformat() if req.created_at else None,
            # Enough to render the org view page for a requester who is not yet
            # a member, so the card can link to it before approval.
            "type": org.type,
            "country": org.country,
            "region": org.region,
            "address": org.address,
            "contact_email": org.contact_email,
        }
        for req, org in result.all()
    ]


# ── invitations (a member invites someone; that person accepts) ─────────────

@router.get("/my_invitations")
async def my_invitations(
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
):
    """Pending invitations addressed to the caller."""
    inviter = Profile.__table__.alias("inviter")
    result = await db.execute(
        select(OrgInvitation, Organization, inviter.c.full_name, inviter.c.username)
        .join(Organization, Organization.id == OrgInvitation.organization_id)
        .outerjoin(inviter, inviter.c.id == OrgInvitation.invited_by)
        .where(
            OrgInvitation.profile_id == profile.id,
            OrgInvitation.status == "pending",
        )
        .order_by(OrgInvitation.created_at)
    )
    return [
        {
            "id": str(inv.id),
            "organization_id": str(inv.organization_id),
            "organization_name": org.name,
            "type": org.type,
            "country": org.country,
            "region": org.region,
            "address": org.address,
            "role": inv.role,
            "invited_by_name": inv_full_name or inv_username or "",
            "created_at": inv.created_at.isoformat() if inv.created_at else None,
        }
        for inv, org, inv_full_name, inv_username in result.all()
    ]


async def _my_pending_invitation(db: AsyncSession, invitation_id: str, profile: Profile) -> OrgInvitation:
    import uuid as _uuid
    try:
        inv_uuid = _uuid.UUID(invitation_id)
    except (ValueError, TypeError):
        raise HTTPException(status_code=400, detail="Invalid invitation id")
    inv = await db.get(OrgInvitation, inv_uuid)
    # Someone else's invitation reads as missing, not forbidden.
    if not inv or inv.profile_id != profile.id:
        raise HTTPException(status_code=404, detail="Invitation not found")
    if inv.status != "pending":
        raise HTTPException(status_code=409, detail="This invitation was already answered")
    return inv


@router.post("/invitations/{invitation_id}/accept")
async def accept_invitation(
    invitation_id: str,
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
):
    inv = await _my_pending_invitation(db, invitation_id, profile)
    membership = await db.scalar(
        select(OrgUser).where(
            OrgUser.organization_id == inv.organization_id,
            OrgUser.profile_id == profile.id,
        )
    )
    if membership:
        # Already a member (e.g. joined another way): upgrade to the invited
        # role only if it is admin; never downgrade an existing admin.
        if inv.role == "admin":
            membership.role = "admin"
    else:
        db.add(OrgUser(
            profile_id=profile.id,
            organization_id=inv.organization_id,
            role=inv.role,
        ))
    # Any open join request is now moot.
    pending_request = await db.scalar(
        select(OrgJoinRequest).where(
            OrgJoinRequest.organization_id == inv.organization_id,
            OrgJoinRequest.profile_id == profile.id,
            OrgJoinRequest.status == "pending",
        )
    )
    if pending_request:
        pending_request.status = "approved"
        pending_request.reviewed_at = func.now()
    inv.status = "accepted"
    inv.responded_at = func.now()
    org_name = await db.scalar(select(Organization.name).where(Organization.id == inv.organization_id))
    await db.commit()
    return {
        "message": "Invitation accepted",
        "organization_id": str(inv.organization_id),
        "name": org_name,
        "role": inv.role,
    }


@router.post("/invitations/{invitation_id}/decline")
async def decline_invitation(
    invitation_id: str,
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
):
    inv = await _my_pending_invitation(db, invitation_id, profile)
    inv.status = "declined"
    inv.responded_at = func.now()
    await db.commit()
    return {"message": "Invitation declined"}


@router.get("/{org_id}/join_requests")
async def list_join_requests(
    org_id: str,
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
):
    """Pending membership requests for an organization (admins only)."""
    import uuid as _uuid
    try:
        org_uuid = _uuid.UUID(org_id)
    except (ValueError, TypeError):
        raise HTTPException(status_code=400, detail="Invalid organization id")

    if profile.get_role_for_org(org_uuid) != "admin":
        raise HTTPException(status_code=403, detail="Only admins can view join requests")

    result = await db.execute(
        select(OrgJoinRequest, Profile.full_name, Profile.username, User.email)
        .join(Profile, Profile.id == OrgJoinRequest.profile_id)
        .join(User, User.id == Profile.id)
        .where(
            OrgJoinRequest.organization_id == org_uuid,
            OrgJoinRequest.status == "pending",
        )
        .order_by(OrgJoinRequest.created_at)
    )
    return [
        {
            "id": str(req.id),
            "name": full_name or username,
            "username": username,
            "email": email,
            "role": req.role,
            "created_at": req.created_at.isoformat() if req.created_at else None,
        }
        for req, full_name, username, email in result.all()
    ]


@router.post("/{org_id}/join_requests/{request_id}/approve")
async def approve_join_request(
    org_id: str,
    request_id: str,
    role: str = "",
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
):
    """Approve a request: the requester becomes a member of the organization."""
    import uuid as _uuid
    try:
        org_uuid = _uuid.UUID(org_id)
        req_uuid = _uuid.UUID(request_id)
    except (ValueError, TypeError):
        raise HTTPException(status_code=400, detail="Invalid id")

    if profile.get_role_for_org(org_uuid) != "admin":
        raise HTTPException(status_code=403, detail="Only admins can approve requests")

    result = await db.execute(
        select(OrgJoinRequest).where(
            OrgJoinRequest.id == req_uuid,
            OrgJoinRequest.organization_id == org_uuid,
        )
    )
    request = result.scalar_one_or_none()
    if not request:
        raise HTTPException(status_code=404, detail="Request not found")
    if request.status != "pending":
        raise HTTPException(
            status_code=409, detail=f"Request already {request.status}"
        )

    # An approver may grant a different role than requested — including admin,
    # which a requester can never obtain on their own.
    granted = (role or request.role or "technician").strip().lower()
    if granted not in ("admin", "technician", "clinical_staff", "engineering_staff"):
        raise HTTPException(status_code=400, detail="Invalid role")

    # Query membership directly: get(Profile) would lazy-load org_memberships,
    # which cannot be awaited here.
    already_member = await db.execute(
        select(OrgUser).where(
            OrgUser.organization_id == org_uuid,
            OrgUser.profile_id == request.profile_id,
        )
    )
    if already_member.scalar_one_or_none():
        # Joined through another path in the meantime; just close the request.
        request.status = "approved"
        request.reviewed_at = func.now()
        await db.commit()
        return {"added": 0, "skipped": 1}

    request.status = "approved"
    request.reviewed_at = func.now()
    # request.role keeps the role that was *requested* (history); the granted
    # role lives on the org_users row. The table's CHECK forbids admin here.
    db.add(OrgUser(
        organization_id=org_uuid,
        profile_id=request.profile_id,
        role=granted,
    ))
    await db.commit()
    return {"added": 1, "skipped": 0, "role": granted}


@router.post("/{org_id}/join_requests/{request_id}/reject")
async def reject_join_request(
    org_id: str,
    request_id: str,
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
):
    """Reject a pending request. The requester may request again later."""
    import uuid as _uuid
    try:
        org_uuid = _uuid.UUID(org_id)
        req_uuid = _uuid.UUID(request_id)
    except (ValueError, TypeError):
        raise HTTPException(status_code=400, detail="Invalid id")

    if profile.get_role_for_org(org_uuid) != "admin":
        raise HTTPException(status_code=403, detail="Only admins can reject requests")

    result = await db.execute(
        select(OrgJoinRequest).where(
            OrgJoinRequest.id == req_uuid,
            OrgJoinRequest.organization_id == org_uuid,
        )
    )
    request = result.scalar_one_or_none()
    if not request:
        raise HTTPException(status_code=404, detail="Request not found")
    if request.status != "pending":
        raise HTTPException(
            status_code=409, detail=f"Request already {request.status}"
        )

    request.status = "rejected"
    request.reviewed_at = func.now()
    await db.commit()
    return {"rejected": 1}


@router.delete("/join_requests/{request_id}")
async def cancel_join_request(
    request_id: str,
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
):
    """Withdraw one's own pending request. Kept as a history row so the same
    user can request again later."""
    import uuid as _uuid
    try:
        req_uuid = _uuid.UUID(request_id)
    except (ValueError, TypeError):
        raise HTTPException(status_code=400, detail="Invalid id")

    result = await db.execute(
        select(OrgJoinRequest).where(
            OrgJoinRequest.id == req_uuid,
            OrgJoinRequest.profile_id == profile.id,
        )
    )
    request = result.scalar_one_or_none()
    if not request:
        raise HTTPException(status_code=404, detail="Request not found")
    if request.status != "pending":
        raise HTTPException(
            status_code=409, detail=f"Request already {request.status}"
        )

    request.status = "cancelled"
    request.reviewed_at = func.now()
    await db.commit()
    return {"cancelled": 1}


@router.delete("/{org_id}")
async def delete_organization(
    org_id: str,
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
):
    import uuid as _uuid
    try:
        org_uuid = _uuid.UUID(org_id)
    except (ValueError, TypeError):
        raise HTTPException(status_code=400, detail="Invalid organization id")

    if profile.get_role_for_org(org_uuid) != "admin":
        raise HTTPException(status_code=403, detail="Only organization admins can delete organizations")

    result = await db.execute(select(Organization).where(Organization.id == org_uuid))
    org = result.scalar_one_or_none()
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found")

    devices = await db.scalar(
        select(Device.id).where(or_(
            Device.organization_id == org_uuid,
            Device.organization_maintenance_id == org_uuid,
            Device.healthsite_id == org_uuid,
        )).limit(1)
    )
    if devices:
        raise HTTPException(status_code=400, detail="Organization has registered devices")

    await db.execute(delete(OrgUser).where(OrgUser.organization_id == org_uuid))
    await db.delete(org)
    await db.commit()
    return {"message": "Organization deleted"}


def _member_org_check(profile: Profile, org_uuid) -> None:
    if profile.get_role_for_org(org_uuid) != "admin":
        raise HTTPException(status_code=403, detail="Only organization admins can manage members")


@router.get("/{org_id}/members")
async def get_organization_members(
    org_id: str,
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
):
    import uuid as _uuid
    try:
        org_uuid = _uuid.UUID(org_id)
    except (ValueError, TypeError):
        raise HTTPException(status_code=400, detail="Invalid organization id")

    if profile.get_role_for_org(org_uuid) != "admin":
        raise HTTPException(status_code=403, detail="Only admins can view organization members")

    result = await db.execute(
        select(Profile, User.email, OrgUser.role)
        .join(OrgUser, OrgUser.profile_id == Profile.id)
        .join(User, User.id == Profile.id)
        .where(OrgUser.organization_id == org_uuid)
        .order_by(Profile.full_name, Profile.username)
    )
    return [
        {
            "id": str(member.id),
            "name": member.full_name or member.username,
            "username": member.username,
            "email": email,
            "role": role,
        }
        for member, email, role in result.all()
    ]


@router.get("/{org_id}/search_profiles")
async def search_profiles(
    org_id: str,
    q: str = "",
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
):
    import uuid as _uuid
    try:
        org_uuid = _uuid.UUID(org_id)
    except (ValueError, TypeError):
        raise HTTPException(status_code=400, detail="Invalid organization id")

    if profile.get_role_for_org(org_uuid) != "admin":
        raise HTTPException(status_code=403, detail="Only admins can search profiles")

    query = q.strip()
    existing = select(OrgUser.profile_id).where(OrgUser.organization_id == org_uuid)
    stmt = (
        select(Profile, User.email)
        .join(User, User.id == Profile.id)
        .where(Profile.id.not_in(existing))
        .order_by(Profile.full_name, Profile.username)
    )
    if query:
        pattern = f"%{query}%"
        stmt = stmt.where(
            or_(
                Profile.full_name.ilike(pattern),
                Profile.username.ilike(pattern),
                User.email.ilike(pattern),
            )
        )
    stmt = stmt.limit(20)
    result = await db.execute(stmt)
    return [
        {
            "id": str(profile_row.id),
            "username": profile_row.username,
            "full_name": profile_row.full_name,
            "email": email,
        }
        for profile_row, email in result.all()
    ]


@router.post("/{org_id}/members")
async def add_organization_member(
    org_id: str,
    body: MemberAdd,
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
):
    import uuid as _uuid
    try:
        org_uuid = _uuid.UUID(org_id)
        member_uuid = _uuid.UUID(body.profile_id)
    except (ValueError, TypeError):
        raise HTTPException(status_code=400, detail="Invalid organization or profile id")

    if profile.get_role_for_org(org_uuid) != "admin":
        raise HTTPException(status_code=403, detail="Only admins can add organization members")

    if body.role not in VALID_MEMBER_ROLES:
        raise HTTPException(status_code=400, detail="Invalid organization role")

    existing = await db.execute(
        select(OrgUser).where(
            OrgUser.organization_id == org_uuid,
            OrgUser.profile_id == member_uuid,
        )
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Profile is already an organization member")

    profile_exists = await db.execute(
        select(Profile).where(Profile.id == member_uuid)
    )
    if not profile_exists.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Profile not found")

    db.add(OrgUser(
        profile_id=member_uuid,
        organization_id=org_uuid,
        role=body.role,
    ))
    await db.commit()
    return {"message": "Organization member added"}


@router.post("/{org_id}/invite")
async def invite_organization_member(
    org_id: str,
    body: MemberInvite,
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
):
    """Add a user to the organization and email them a link to set a password.

    Works both for people who already have a FixMyMedTech account and for those
    who do not: a missing account is created (verified, with a random password
    that the emailed link replaces) and joined to this organization.
    """
    import uuid as _uuid
    try:
        org_uuid = _uuid.UUID(org_id)
    except (ValueError, TypeError):
        raise HTTPException(status_code=400, detail="Invalid organization id")

    if profile.get_role_for_org(org_uuid) != "admin":
        raise HTTPException(status_code=403, detail="Only admins can invite users")

    if body.role not in VALID_MEMBER_ROLES:
        raise HTTPException(status_code=400, detail="Invalid organization role")

    email = str(body.email).strip().lower()

    if not await db.scalar(select(Organization.id).where(Organization.id == org_uuid)):
        raise HTTPException(status_code=404, detail="Organization not found")

    existing = await db.scalar(select(User).where(func.lower(User.email) == email))
    if existing:
        already_member = await db.scalar(
            select(OrgUser.id).where(
                OrgUser.organization_id == org_uuid,
                OrgUser.profile_id == existing.id,
            )
        )
        if already_member:
            raise HTTPException(status_code=409, detail="User is already an organization member")
    user, created_user = await find_or_create_user(db, email, profile)

    db.add(OrgUser(profile_id=user.id, organization_id=org_uuid, role=body.role))
    await db.commit()

    from config.email import send_invitation_email
    from config.users import FRONTEND_URL

    email_sent = True
    try:
        token = password_setup_token(user)
        await send_invitation_email(email, token, FRONTEND_URL)
    except Exception:
        import logging
        logging.getLogger("email").exception("Failed to send invitation email to %s", email)
        email_sent = False

    return {
        "message": "Invitation sent",
        "email": email,
        "created_user": created_user,
        "email_sent": email_sent,
    }


@router.delete("/{org_id}/members/me")
async def leave_organization(
    org_id: str,
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
):
    import uuid as _uuid
    try:
        org_uuid = _uuid.UUID(org_id)
    except (ValueError, TypeError):
        raise HTTPException(status_code=400, detail="Invalid organization id")

    result = await db.execute(
        select(OrgUser).where(
            OrgUser.organization_id == org_uuid,
            OrgUser.profile_id == profile.id,
        )
    )
    membership = result.scalar_one_or_none()
    if not membership:
        raise HTTPException(status_code=404, detail="Organization membership not found")

    if membership.role == "admin":
        admin_count = await db.scalar(
            select(func.count()).select_from(OrgUser).where(
                OrgUser.organization_id == org_uuid,
                OrgUser.role == "admin",
            )
        )
        if admin_count <= 1:
            raise HTTPException(status_code=400, detail="Add another organization admin before leaving")

    await db.delete(membership)
    await db.commit()
    return {"message": "You left the organization"}


@router.delete("/{org_id}/members/{member_id}")
async def remove_organization_member(
    org_id: str,
    member_id: str,
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
):
    import uuid as _uuid
    try:
        org_uuid = _uuid.UUID(org_id)
        member_uuid = _uuid.UUID(member_id)
    except (ValueError, TypeError):
        raise HTTPException(status_code=400, detail="Invalid organization or member id")

    if profile.get_role_for_org(org_uuid) != "admin":
        raise HTTPException(status_code=403, detail="Only admins can remove organization members")

    result = await db.execute(
        select(OrgUser).where(
            OrgUser.organization_id == org_uuid,
            OrgUser.profile_id == member_uuid,
        )
    )
    membership = result.scalar_one_or_none()
    if not membership:
        raise HTTPException(status_code=404, detail="Organization member not found")

    await db.delete(membership)
    await db.commit()
    return {"message": "Organization member removed"}


@router.patch("/{org_id}/members/{member_id}")
async def update_organization_member(
    org_id: str,
    member_id: str,
    body: MemberRoleUpdate,
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
):
    import uuid as _uuid
    try:
        org_uuid = _uuid.UUID(org_id)
        member_uuid = _uuid.UUID(member_id)
    except (ValueError, TypeError):
        raise HTTPException(status_code=400, detail="Invalid organization or member id")

    if profile.get_role_for_org(org_uuid) != "admin":
        raise HTTPException(status_code=403, detail="Only admins can change organization roles")
    if body.role not in ("admin", "technician", "clinical_staff", "engineering_staff"):
        raise HTTPException(status_code=400, detail="Invalid organization role")

    result = await db.execute(
        select(OrgUser).where(
            OrgUser.organization_id == org_uuid,
            OrgUser.profile_id == member_uuid,
        )
    )
    membership = result.scalar_one_or_none()
    if not membership:
        raise HTTPException(status_code=404, detail="Organization member not found")

    membership.role = body.role
    await db.commit()
    return {"message": "Organization member role updated"}


@router.patch("/{org_id}")
async def update_organization(
    org_id: str,
    body: OrgUpdate,
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
):
    import uuid as _uuid
    try:
        org_uuid = _uuid.UUID(org_id)
    except (ValueError, TypeError):
        raise HTTPException(status_code=400, detail="Invalid organization id")

    role = profile.get_role_for_org(org_uuid)
    if role != "admin":
        raise HTTPException(status_code=403, detail="Only admins can edit organizations")

    result = await db.execute(
        select(Organization).where(Organization.id == org_uuid)
    )
    org = result.scalar_one_or_none()
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found")

    if body.name is not None:
        org.name = body.name
    if body.type is not None:
        if body.type not in ("hospital", "clinic", "health_centre", "lab", "engineering"):
            raise HTTPException(status_code=400, detail="Invalid organization type")
        org.type = body.type
    if body.country is not None:
        org.country = body.country
    if body.region is not None:
        org.region = body.region
    if body.address is not None:
        org.address = body.address
    if body.contact_email is not None:
        org.contact_email = body.contact_email
    if body.latitude is not None or body.longitude is not None:
        lat, lng = _coords(body.latitude, body.longitude)
        if lat is None:
            raise HTTPException(status_code=400, detail="Invalid location")
        org.latitude, org.longitude = lat, lng

    await db.commit()
    await db.refresh(org)
    return {
        "id": str(org.id),
        "name": org.name,
        "country": org.country,
        "region": org.region,
        "address": org.address,
        "contact_email": org.contact_email,
        "latitude": org.latitude,
        "longitude": org.longitude,
    }
