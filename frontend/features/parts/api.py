# api.py — backend calls for parts, device types and flow diagrams.
from urllib.parse import urlencode

import httpx

from config.api import _get, _post, _patch, _delete, _raise, API_URL


async def get_types(token: str):
    return await _get("/api/parts/types", token)

async def get_type(token: str, slug: str):
    return await _get(f"/api/parts/types/{slug}", token)

async def get_classes(token: str):
    return await _get("/api/parts/classes", token)

async def find_parts(token: str, q: str = "", part_class: str = ""):
    params = {k: v for k, v in (("q", q), ("part_class", part_class)) if v}
    return await _get(f"/api/parts/find?{urlencode(params)}", token)

async def get_device_parts(token: str, device_id: str):
    return await _get(f"/api/devices/{device_id}/parts", token)

async def set_device_type(token: str, device_id: str, slug: str):
    headers = {"Authorization": f"Bearer {token}"}
    async with httpx.AsyncClient() as client:
        r = await client.put(f"{API_URL}/api/devices/{device_id}/device-type",
                             json={"slug": slug or None}, headers=headers)
        _raise(r)
        return r.json()

async def add_part(token: str, device_id: str, data: dict):
    return await _post(f"/api/devices/{device_id}/parts", data, token)

async def add_from_template(token: str, device_id: str):
    return await _post(f"/api/devices/{device_id}/parts/from-template", {}, token)

async def update_part(token: str, device_id: str, part_id: str, data: dict):
    return await _patch(f"/api/devices/{device_id}/parts/{part_id}", data, token)

async def delete_part(token: str, device_id: str, part_id: str):
    return await _delete(f"/api/devices/{device_id}/parts/{part_id}", token)
