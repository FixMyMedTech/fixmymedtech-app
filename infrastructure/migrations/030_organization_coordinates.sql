-- 030_organization_coordinates.sql
-- GPS position of an organization (health facility). Filled when a facility
-- is created in the app (the browser's location) or imported from
-- healthsites.io / OpenStreetMap (the facility's own coordinates). Older rows
-- stay NULL. Used to sort and de-duplicate facilities by distance.
--
-- Idempotent: safe to re-run.

ALTER TABLE fixmymedtech.organizations
  ADD COLUMN IF NOT EXISTS latitude  DOUBLE PRECISION,
  ADD COLUMN IF NOT EXISTS longitude DOUBLE PRECISION;

ALTER TABLE fixmymedtech.organizations
  DROP CONSTRAINT IF EXISTS organizations_coordinates_check;

ALTER TABLE fixmymedtech.organizations
  ADD CONSTRAINT organizations_coordinates_check CHECK (
    (latitude IS NULL AND longitude IS NULL)
    OR (latitude BETWEEN -90 AND 90 AND longitude BETWEEN -180 AND 180)
  );

CREATE INDEX IF NOT EXISTS ix_organizations_coordinates
  ON fixmymedtech.organizations (latitude, longitude)
  WHERE latitude IS NOT NULL;
