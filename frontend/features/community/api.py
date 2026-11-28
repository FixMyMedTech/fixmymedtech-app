# api.py — community endpoints.

from config.api import _post


async def send_join_request(data: dict):
    """Public: no token. The backend stores the request; the team follows up."""
    return await _post("/api/community/join-requests", data)
