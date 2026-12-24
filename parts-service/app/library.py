# library.py — the generic knowledge: part classes and device types.
import json

from app import config

_data = json.loads((config.ROOT / "data" / "generic_bom.json").read_text(encoding="utf-8"))
CLASSES = {c["slug"]: c for c in _data["part_classes"]}
TYPES = {t["slug"]: t for t in _data["device_types"]}
# The top level of the part categories: what a part does (README, "Part categories").
FAMILIES = [f["slug"] for f in _data["families"]] + ["other"]


def class_name(slug: str) -> str:
    c = CLASSES.get(slug)
    return c["name"] if c else (slug or "").replace("_", " ")


def guess_type(text: str) -> str | None:
    """Best device type for free text such as a platform category or device name."""
    words = set((text or "").lower().replace("-", " ").replace("_", " ").split())
    best, score = None, 0
    for slug, t in TYPES.items():
        tw = set(slug.split("_")) | set(t["name"].lower().split("(")[0].split())
        hit = len(words & tw)
        if hit > score:
            best, score = slug, hit
    return best
