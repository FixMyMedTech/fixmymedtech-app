"""One walk through the service: python tests/test_flow.py"""
import io
import os
import sys
import tempfile
from pathlib import Path

os.environ.update(STORAGE_DIR=tempfile.mkdtemp(), BOOTSTRAP_API_KEY="fmp_test", SECRET_KEY="test",
                  VISION_SEGMENTER="", ANTHROPIC_API_KEY="")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient
from PIL import Image

from app.auth import create_workspace
from app.db import Session
from app.main import app


def photo():
    buf = io.BytesIO()
    exif = Image.Exif()
    exif[0x010F] = "secret-camera"
    Image.new("RGB", (640, 480), "gray").save(buf, "JPEG", exif=exif)
    return buf.getvalue()


with TestClient(app) as c:
    api = {"Authorization": "Bearer fmp_test"}
    assert c.get("/api/v1/device-types").status_code == 401
    assert len(c.get("/api/v1/device-types", headers=api).json()) == 37

    generic = c.get("/api/v1/bom?type=oxygen_concentrator", headers=api).json()
    assert generic["confirmed"] == 0 and {x["status"] for x in generic["lines"]} == {"generic"}

    s = c.post("/api/v1/sessions", headers=api, json={"type": "oxygen_concentrator", "brand": "Invacare",
                                                     "model": "Perfecto2", "external_ref": "dev-1"}).json()
    path = "/s/" + s["url"].rsplit("/s/", 1)[1]
    assert "Invacare Perfecto2" in c.get(path).text
    for tab in ("parts", "flows", "manuals"):
        assert c.get(f"{path}?tab={tab}").status_code == 200

    # A photo step can't be closed without a photo or a reason.
    r = c.post(f"{path}/step", data={"step": "open"}, follow_redirects=False)
    assert "need_photo" in r.headers["location"]
    r = c.post(f"/api/v1/sessions/{s['id']}/photos", headers=api, data={"step": "open", "shared": "true"},
               files={"photo": ("a.jpg", photo(), "image/jpeg")})
    pid = r.json()["id"]
    served = Image.open(io.BytesIO(c.get(f"{path}/photo/{pid}").content))
    assert not served.getexif(), "metadata must be stripped"
    c.post(f"{path}/step", data={"step": "open", "note": "4 x PH2 screws at the back", "share_note": "1"})

    c.post(f"{path}/part", data={"class_slug": "oilless_compressor", "verdict": "present",
                                 "mpn": "2660CE32", "photo_id": pid})
    c.post(f"{path}/part", data={"class_slug": "humidifier_chamber", "verdict": "absent"})
    bom = c.get("/api/v1/bom?brand=invacare&model=perfecto 2", headers=api).json()
    by_class = {x["class"]: x for x in bom["lines"]}
    assert by_class["oilless_compressor"]["status"] == "confirmed"
    assert by_class["oilless_compressor"]["why"]["found_in_opened_models"] == [1, 1]
    assert by_class["humidifier_chamber"]["status"] == "absent"
    assert bom["confirmed"] == 1

    # A manual adds lines with their page; an engineer's answer outranks it.
    c.post("/api/v1/manuals/parts", headers=api, json={
        "type": "oxygen_concentrator", "brand": "Invacare", "model": "Perfecto2", "title": "Service manual",
        "parts": [{"name": "Muffler", "class_slug": "muffler", "page": 27},
                  {"name": "Compressor", "class_slug": "oilless_compressor", "page": 34}]})
    bom = c.get("/api/v1/bom?brand=Invacare&model=Perfecto2", headers=api).json()
    by_class = {x["class"]: x for x in bom["lines"]}
    assert by_class["muffler"]["status"] == "manual"
    assert by_class["oilless_compressor"]["status"] == "confirmed"
    assert by_class["oilless_compressor"]["why"]["manual_pages"][0]["page"] == "34"

    # The next engineer on the same model sees the shared note and photo.
    s2 = c.post("/api/v1/sessions", headers=api, json={"brand": "Invacare", "model": "Perfecto2"}).json()
    path2 = "/s/" + s2["url"].rsplit("/s/", 1)[1]
    page = c.get(f"{path2}?tab=guide&step=open").text
    assert "4 x PH2 screws" in page and f"/photo/{pid}" in page

    # Another workspace can't read this session.
    with Session() as db:
        _, other = create_workspace(db, "Other")
    assert c.get(f"/api/v1/sessions/{s['id']}", headers={"Authorization": f"Bearer {other}"}).status_code == 404
    assert c.get(f"{path}/export").text.startswith("# Invacare Perfecto2")
    assert c.get("/s/nope").status_code == 404

print("all checks passed")
