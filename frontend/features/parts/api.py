# api.py — client of the Parts & Teardown service (parts-service/, its own app).
# The platform only holds the service's address and a workspace key; without
# them every teardown link is hidden.
import os

import httpx

URL = os.getenv("PARTS_SERVICE_URL", "").rstrip("/")
KEY = os.getenv("PARTS_SERVICE_KEY", "")


def enabled() -> bool:
    return bool(URL and KEY)


async def _call(method: str, path: str, **kw):
    async with httpx.AsyncClient(base_url=URL, headers={"Authorization": f"Bearer {KEY}"}, timeout=20) as c:
        r = await c.request(method, path, **kw)
        r.raise_for_status()
        return r.json()


async def device_types():
    return await _call("GET", "/api/v1/device-types")


async def bom(brand: str, model: str):
    """None when the service doesn't know this model yet."""
    try:
        return await _call("GET", "/api/v1/bom", params={"brand": brand, "model": model})
    except httpx.HTTPStatusError as e:
        if e.response.status_code == 404:
            return None
        raise


async def create_session(data: dict):
    return await _call("POST", "/api/v1/sessions", json=data)
