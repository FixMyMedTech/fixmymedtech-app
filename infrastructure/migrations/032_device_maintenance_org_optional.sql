-- 032_device_maintenance_org_optional.sql
-- A device may have no maintenance organization (nobody services it).
-- Numbered 032 so it does not collide with 029-031 on unreleased branches;
-- the runner tracks files by name, so the gap is harmless.

ALTER TABLE fixmymedtech.devices
    ALTER COLUMN organization_maintenance_id DROP NOT NULL;
