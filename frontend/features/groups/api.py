from config.api import _get, _post, _patch, _delete


async def get_organizations(token: str = None):
    return await _get("/api/organizations/", token=token)


async def get_my_organizations(token: str):
    return await _get("/api/organizations/my_organizations", token=token)


async def get_organization_members(token: str, org_id: str):
    return await _get(f"/api/organizations/{org_id}/members", token=token)


async def search_profiles(token: str, org_id: str, q: str):
    from urllib.parse import quote
    return await _get(f"/api/organizations/{org_id}/search_profiles?q={quote(q)}", token=token)


async def add_organization_member(token: str, org_id: str, data: dict):
    return await _post(f"/api/organizations/{org_id}/members", data, token=token)


async def join_organization(token: str, org_id: str, role: str = "technician",
                            admin_email: str = ""):
    """Ask to join an existing org. Needs an admin's approval to take effect;
    an org with no admin yet needs `admin_email`, who is invited to run it."""
    data = {"org_id": org_id, "role": role}
    if admin_email:
        data["admin_email"] = admin_email
    return await _post("/api/organizations/join", data, token=token)


async def get_join_requests(token: str, org_id: str):
    return await _get(f"/api/organizations/{org_id}/join_requests", token=token)


async def get_my_join_requests(token: str):
    """The caller's own pending join requests."""
    return await _get("/api/organizations/my_join_requests", token=token)


async def cancel_join_request(token: str, request_id: str):
    return await _delete(f"/api/organizations/join_requests/{request_id}", token=token)


async def approve_join_request(token: str, org_id: str, request_id: str, role: str = ""):
    return await _post(
        f"/api/organizations/{org_id}/join_requests/{request_id}/approve",
        {"role": role},
        token=token,
    )


async def reject_join_request(token: str, org_id: str, request_id: str):
    return await _post(
        f"/api/organizations/{org_id}/join_requests/{request_id}/reject",
        {},
        token=token,
    )


async def invite_organization_member(token: str, org_id: str, data: dict):
    return await _post(f"/api/organizations/{org_id}/invite", data, token=token)


async def remove_organization_member(token: str, org_id: str, member_id: str):
    return await _delete(f"/api/organizations/{org_id}/members/{member_id}", token=token)


async def leave_organization(token: str, org_id: str):
    return await _delete(f"/api/organizations/{org_id}/members/me", token=token)


async def delete_organization(token: str, org_id: str):
    return await _delete(f"/api/organizations/{org_id}", token=token)


async def update_organization_member(token: str, org_id: str, member_id: str, role: str):
    return await _patch(f"/api/organizations/{org_id}/members/{member_id}", {"role": role}, token=token)


async def update_organization(token: str, org_id: str, data: dict):
    return await _patch(f"/api/organizations/{org_id}", data, token=token)


# ── Healthsites ──────────────────────────────────────────────

async def create_healthsite(token: str, data: dict):
    return await _post("/api/healthsites/", data, token=token)


async def update_healthsite(token: str, healthsite_id: str, data: dict):
    return await _patch(f"/api/healthsites/{healthsite_id}", data, token=token)


async def delete_healthsite(token: str, healthsite_id: str):
    return await _delete(f"/api/healthsites/{healthsite_id}", token=token)


async def search_healthsites(token: str, data: dict):
    # A wide nearby search walks several rings on healthsites.io (up to ~18 s
    # on the backend); stay under the 30 s the public proxy waits.
    return await _post("/api/healthsites/search", data, token=token, timeout=25)


async def import_healthsite(token: str, facility: dict, role: str = "technician",
                            admin_email: str = ""):
    body = {"facility": facility, "role": role}
    if admin_email:
        body["admin_email"] = admin_email
    return await _post("/api/healthsites/import", body, token=token)


# ── Invitations (someone invited the caller to an organization) ─────────────

async def get_my_invitations(token: str):
    return await _get("/api/organizations/my_invitations", token=token)


async def accept_invitation(token: str, invitation_id: str):
    return await _post(f"/api/organizations/invitations/{invitation_id}/accept", {}, token=token)


async def decline_invitation(token: str, invitation_id: str):
    return await _post(f"/api/organizations/invitations/{invitation_id}/decline", {}, token=token)


async def search_maintenance_teams(token: str, q: str = "", lat: str = "", lng: str = "",
                                   radius_km: str = "50"):
    from urllib.parse import urlencode
    params = {k: v for k, v in (("q", q), ("lat", lat), ("lng", lng), ("radius_km", radius_km)) if v}
    return await _get(f"/api/organizations/maintenance_teams?{urlencode(params)}", token=token)
