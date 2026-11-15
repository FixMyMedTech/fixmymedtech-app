# utils/invitations.py
# Shared code for inviting people into an organization by email.
#
#   find_or_create_user()  : look up an account by email, or create one with a
#                            random password that the emailed link replaces.
#   password_setup_token() : a reset-password JWT, so the link lets a new user
#                            set their own password.
#   stage_org_invitation() : record a pending OrgInvitation (the person accepts
#                            it after logging in). Does not commit.
#   invitation_email_job() : the email's data, built after the commit.
#   deliver_org_invitation(): send it (run as a background task).

import logging
import uuid as _uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from models.models import OrgInvitation, OrgUser, Organization, Profile, User

logger = logging.getLogger("email")

INVITABLE_ROLES = ("admin", "technician", "clinical_staff", "engineering_staff")


def _username_base(email: str) -> str:
    local = email.split("@")[0].lower()
    cleaned = "".join(ch if (ch.isalnum() or ch in "._-") else "_" for ch in local)
    return (cleaned.strip("._-") or "user")[:60]


async def _unique_username(db: AsyncSession, base: str) -> str:
    candidate = base
    suffix = 1
    while await db.scalar(select(Profile.id).where(Profile.username == candidate)):
        suffix += 1
        candidate = f"{base}{suffix}"
    return candidate


async def find_or_create_user(db: AsyncSession, email: str, inviter: Profile) -> tuple[User, bool]:
    """Return (user, created). A new account is verified, has a random password
    and a Profile, and credits the inviter. Flushes but does not commit."""
    email = email.strip().lower()
    # Case-insensitive: avoids a unique-constraint error on legacy mixed-case rows.
    user = await db.scalar(select(User).where(func.lower(User.email) == email))
    if user:
        return user, False

    from pwdlib import PasswordHash
    from pwdlib.hashers.bcrypt import BcryptHasher
    user = User(
        email=email,
        hashed_password=PasswordHash(hashers=[BcryptHasher()]).hash(_uuid.uuid4().hex),
        is_active=True,
        is_superuser=False,
        # The emailed link authenticates them, so no separate verification step.
        is_verified=True,
        full_name=email.split("@")[0].replace(".", " ").title(),
        # Credit only the person who created the account. Re-inviting
        # someone who already exists must not rewrite their attribution.
        invited_by=inviter.id,
    )
    db.add(user)
    await db.flush()
    db.add(Profile(
        id=user.id,
        username=await _unique_username(db, _username_base(email)),
        full_name=user.full_name,
    ))
    await db.flush()
    return user, True


def password_setup_token(user: User) -> str:
    """Password-setup token, using the fastapi-users reset-password contract."""
    from fastapi_users.jwt import generate_jwt
    from config.users import JWT_SECRET, _password_helper
    return generate_jwt(
        {
            "sub": str(user.id),
            "password_fgpt": _password_helper.hash(user.hashed_password),
            "aud": "fastapi-users:reset",
        },
        JWT_SECRET,
        3600,
    )


class InvitationError(Exception):
    """Raised when an invitation cannot be staged. .status is an HTTP code."""

    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status = status
        self.detail = detail


async def stage_org_invitation(
    db: AsyncSession,
    org: Organization,
    email: str,
    inviter: Profile,
    role: str = "admin",
) -> dict:
    """Record a pending invitation for `email` to join `org` with `role`.

    Creates the account if needed. Does not commit and does not send email:
    the caller commits, builds invitation_email_job() from the returned dict
    and sends it with deliver_org_invitation() in a background task.
    """
    if role not in INVITABLE_ROLES:
        raise InvitationError(400, "Invalid organization role")

    user, created = await find_or_create_user(db, email, inviter)
    if user.id == inviter.id:
        raise InvitationError(400, "You cannot invite yourself")

    already_member = await db.scalar(
        select(OrgUser.id).where(
            OrgUser.organization_id == org.id,
            OrgUser.profile_id == user.id,
        )
    )
    if already_member:
        raise InvitationError(409, "User is already an organization member")

    pending = await db.scalar(
        select(OrgInvitation).where(
            OrgInvitation.organization_id == org.id,
            OrgInvitation.profile_id == user.id,
            OrgInvitation.status == "pending",
        )
    )
    if pending:
        # Re-inviting refreshes the role and resends the email.
        pending.role = role
        pending.invited_by = inviter.id
    else:
        db.add(OrgInvitation(
            organization_id=org.id,
            profile_id=user.id,
            role=role,
            status="pending",
            invited_by=inviter.id,
        ))

    return {
        "email": user.email,
        "user": user,
        "created_user": created,
        "org_name": org.name,
        "role": role,
        "inviter_name": inviter.full_name or inviter.username or "",
    }


def invitation_email_job(staged: dict) -> dict:
    """Everything needed to email a staged invitation, as plain values.

    Built inside the request (after the commit) so the email can be sent from
    a background task without touching the database session.
    """
    from config.users import FRONTEND_URL
    return {
        "email": staged["email"],
        "org_name": staged["org_name"],
        "role": staged["role"],
        "inviter_name": staged["inviter_name"],
        "base_url": FRONTEND_URL,
        "setup_token": password_setup_token(staged["user"]) if staged["created_user"] else None,
    }


async def deliver_org_invitation(job: dict) -> None:
    """Send an invitation email. Meant for BackgroundTasks: SMTP can take
    several seconds, longer than the frontend waits for the API response."""
    from config.email import send_org_invitation_email
    try:
        await send_org_invitation_email(
            job["email"],
            org_name=job["org_name"],
            role=job["role"],
            inviter_name=job["inviter_name"],
            base_url=job["base_url"],
            setup_token=job["setup_token"],
        )
    except Exception:
        logger.exception("Failed to send organization invitation to %s", job["email"])
