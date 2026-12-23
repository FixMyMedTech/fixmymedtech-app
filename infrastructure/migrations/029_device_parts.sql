-- 029_device_parts.sql
-- Break devices down into parts, and show how energy, signals and material
-- flow between them (a functional block diagram) to help diagnosis.
--
-- Three levels:
--   part_classes          generic part library (stepper motor, SMPS, peristaltic pump…)
--   device_types          a kind of device (hematology analyzer, oxygen concentrator…)
--     device_type_parts   its GENERIC bill of materials: which part classes it holds
--     device_type_flows   its flow diagram: energy / signal / material edges between
--                         part classes and outside nodes (mains, patient, sample…)
--   device_parts          the SPECIFIC bill of materials of one registered device:
--                         real parts (manufacturer, MPN, specs), whether they can be
--                         harvested for another device, and their condition.
--
-- part_classes, device_types and their parts/flows are reference data: the
-- backend syncs them on every startup from backend/data/generic_bom.json
-- (utils/bom_library.py), so improving a template is a JSON edit, not a migration.
--
-- Idempotent: safe to re-run.

CREATE TABLE IF NOT EXISTS fixmymedtech.part_classes (
  slug           TEXT PRIMARY KEY,
  name           TEXT NOT NULL,
  part_group     TEXT NOT NULL,
  specs          JSONB NOT NULL DEFAULT '[]'::jsonb,   -- spec names to record, e.g. ["frame size","step angle"]
  salvage_value  TEXT NOT NULL DEFAULT 'medium',
  safety         TEXT,
  CONSTRAINT part_classes_salvage_check CHECK (salvage_value IN ('high', 'medium', 'low'))
);

CREATE TABLE IF NOT EXISTS fixmymedtech.device_types (
  slug             TEXT PRIMARY KEY,
  name             TEXT NOT NULL,
  ifixit_category  TEXT,          -- path in the iFixit Medical Device tree
  emdn_code        TEXT,          -- EU nomenclature, filled later
  gmdn_code        TEXT,          -- GMDN term code, filled later
  category_slug    TEXT REFERENCES fixmymedtech.device_categories(slug) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS fixmymedtech.device_type_parts (
  id               SERIAL PRIMARY KEY,
  device_type_slug TEXT NOT NULL REFERENCES fixmymedtech.device_types(slug) ON DELETE CASCADE,
  part_class_slug  TEXT NOT NULL REFERENCES fixmymedtech.part_classes(slug),
  qty_hint         TEXT,
  subsystem        TEXT NOT NULL,
  role             TEXT,
  sort             INT NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS ix_device_type_parts_type ON fixmymedtech.device_type_parts (device_type_slug);

CREATE TABLE IF NOT EXISTS fixmymedtech.device_type_flows (
  id               SERIAL PRIMARY KEY,
  device_type_slug TEXT NOT NULL REFERENCES fixmymedtech.device_types(slug) ON DELETE CASCADE,
  from_node        TEXT NOT NULL,   -- a part class slug, or an outside node (mains, patient…)
  to_node          TEXT NOT NULL,
  kind             TEXT NOT NULL,
  label            TEXT,
  sort             INT NOT NULL DEFAULT 0,
  CONSTRAINT device_type_flows_kind_check CHECK (kind IN ('energy', 'signal', 'material'))
);
CREATE INDEX IF NOT EXISTS ix_device_type_flows_type ON fixmymedtech.device_type_flows (device_type_slug);

ALTER TABLE fixmymedtech.devices
  ADD COLUMN IF NOT EXISTS device_type_slug TEXT REFERENCES fixmymedtech.device_types(slug) ON DELETE SET NULL;

CREATE TABLE IF NOT EXISTS fixmymedtech.device_parts (
  id               UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  device_id        UUID NOT NULL REFERENCES fixmymedtech.devices(id) ON DELETE CASCADE,
  part_class_slug  TEXT REFERENCES fixmymedtech.part_classes(slug) ON DELETE SET NULL,
  subsystem        TEXT,
  name             TEXT NOT NULL,       -- what the engineer calls it, e.g. "Pump motor"
  manufacturer     TEXT,
  mpn              TEXT,                -- manufacturer part number as printed, e.g. LRS-150-24
  oem_part_number  TEXT,                -- the device maker's own spare part number
  specs            TEXT,                -- free text for now, e.g. "24 V, 6.5 A"
  quantity         INT NOT NULL DEFAULT 1,
  condition        TEXT NOT NULL DEFAULT 'unknown',
  harvestable      BOOLEAN NOT NULL DEFAULT FALSE,   -- can be taken out for another device
  notes            TEXT,
  added_by         UUID REFERENCES fixmymedtech.profiles(id) ON DELETE SET NULL,
  created_at       TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at       TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  CONSTRAINT device_parts_condition_check CHECK (condition IN ('unknown', 'working', 'faulty', 'tested_ok', 'removed')),
  CONSTRAINT device_parts_quantity_check CHECK (quantity > 0)
);
CREATE INDEX IF NOT EXISTS ix_device_parts_device ON fixmymedtech.device_parts (device_id);
CREATE INDEX IF NOT EXISTS ix_device_parts_class ON fixmymedtech.device_parts (part_class_slug);
CREATE INDEX IF NOT EXISTS ix_device_parts_mpn ON fixmymedtech.device_parts (lower(mpn));
