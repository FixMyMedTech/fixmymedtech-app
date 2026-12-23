# utils/bom_library.py — sync the generic parts library into the database.
#
# backend/data/generic_bom.json holds the reference data for breaking devices
# down into parts:
#   part_classes   generic part library (slug, name, group, specs to record,
#                  salvage value, safety note)
#   device_types   kinds of device, each with its generic bill of materials
#                  (parts) and its flow diagram (flows: energy / signal /
#                  material edges between part classes and outside nodes).
#
# It is synced on every startup so improving a template is a JSON edit. Part
# classes and device types are upserted (never deleted: devices and parts may
# point at them); each type's parts and flows are replaced as a whole.
# EMDN/GMDN codes and the device-category link are left alone when the JSON
# has none, so they can be filled in through SQLAdmin.

import json
import logging
from pathlib import Path

from sqlalchemy import text

log = logging.getLogger(__name__)

DATA_FILE = Path(__file__).resolve().parent.parent / "data" / "generic_bom.json"
S = "fixmymedtech"


def load_library() -> dict:
    with DATA_FILE.open(encoding="utf-8") as f:
        return json.load(f)


async def sync_bom_library(engine) -> None:
    if not DATA_FILE.exists():
        log.warning("bom library: %s not found, skipping", DATA_FILE)
        return
    data = load_library()
    classes = data.get("part_classes", [])
    types = data.get("device_types", [])
    async with engine.begin() as conn:
        for pc in classes:
            await conn.execute(text(f"""
                INSERT INTO {S}.part_classes (slug, name, part_group, specs, salvage_value, safety)
                VALUES (:slug, :name, :grp, CAST(:specs AS JSONB), :salvage, :safety)
                ON CONFLICT (slug) DO UPDATE SET
                  name = EXCLUDED.name, part_group = EXCLUDED.part_group, specs = EXCLUDED.specs,
                  salvage_value = EXCLUDED.salvage_value, safety = EXCLUDED.safety
            """), {
                "slug": pc["slug"], "name": pc["name"], "grp": pc.get("group") or "other",
                "specs": json.dumps(pc.get("specs") or []),
                "salvage": pc.get("salvage_value") if pc.get("salvage_value") in ("high", "medium", "low") else "medium",
                "safety": pc.get("safety"),
            })
        for dt in types:
            await conn.execute(text(f"""
                INSERT INTO {S}.device_types (slug, name, ifixit_category, emdn_code, gmdn_code)
                VALUES (:slug, :name, :ifixit, :emdn, :gmdn)
                ON CONFLICT (slug) DO UPDATE SET
                  name = EXCLUDED.name, ifixit_category = EXCLUDED.ifixit_category,
                  emdn_code = COALESCE(EXCLUDED.emdn_code, {S}.device_types.emdn_code),
                  gmdn_code = COALESCE(EXCLUDED.gmdn_code, {S}.device_types.gmdn_code)
            """), {"slug": dt["slug"], "name": dt["name"], "ifixit": dt.get("ifixit_category"),
                   "emdn": dt.get("emdn_code"), "gmdn": dt.get("gmdn_code")})
            await conn.execute(text(f"DELETE FROM {S}.device_type_parts WHERE device_type_slug = :s"),
                               {"s": dt["slug"]})
            await conn.execute(text(f"DELETE FROM {S}.device_type_flows WHERE device_type_slug = :s"),
                               {"s": dt["slug"]})
            for i, p in enumerate(dt.get("parts", [])):
                await conn.execute(text(f"""
                    INSERT INTO {S}.device_type_parts
                      (device_type_slug, part_class_slug, qty_hint, subsystem, role, sort)
                    VALUES (:t, :pc, :q, :sub, :role, :i)
                """), {"t": dt["slug"], "pc": p["part_class"], "q": p.get("qty_hint"),
                       "sub": p.get("subsystem") or "other", "role": p.get("role"), "i": i})
            for i, fl in enumerate(dt.get("flows", [])):
                if fl.get("kind") not in ("energy", "signal", "material"):
                    continue
                await conn.execute(text(f"""
                    INSERT INTO {S}.device_type_flows
                      (device_type_slug, from_node, to_node, kind, label, sort)
                    VALUES (:t, :f, :to, :k, :l, :i)
                """), {"t": dt["slug"], "f": fl["from"], "to": fl["to"], "k": fl["kind"],
                       "l": fl.get("label"), "i": i})
    log.info("bom library: synced %d part classes, %d device types", len(classes), len(types))
