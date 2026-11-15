-- 029_org_invitations.sql
-- Invitations to join an organization, sent by a member to a person by email.
--
-- This is the reverse of org_join_requests: there the person asks and an admin
-- approves; here a member invites and the invited person accepts. It is used
-- when someone creates or imports a health facility and invites the person who
-- will administer it. Only an accepted invitation becomes an org_users row.
--
-- Idempotent: safe to re-run.

CREATE TABLE IF NOT EXISTS fixmymedtech.org_invitations (
  id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID NOT NULL REFERENCES fixmymedtech.organizations(id) ON DELETE CASCADE,
  profile_id      UUID NOT NULL REFERENCES fixmymedtech.profiles(id) ON DELETE CASCADE,
  role            TEXT NOT NULL DEFAULT 'admin',
  status          TEXT NOT NULL DEFAULT 'pending',
  invited_by      UUID REFERENCES fixmymedtech.profiles(id) ON DELETE SET NULL,
  created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  responded_at    TIMESTAMPTZ,
  CONSTRAINT org_invitations_role_check
    CHECK (role IN ('admin', 'technician', 'clinical_staff', 'engineering_staff')),
  CONSTRAINT org_invitations_status_check
    CHECK (status IN ('pending', 'accepted', 'declined', 'cancelled'))
);

-- At most one open invitation per (org, person); answered rows are history.
CREATE UNIQUE INDEX IF NOT EXISTS uq_org_invitations_open
  ON fixmymedtech.org_invitations (organization_id, profile_id)
  WHERE status = 'pending';

CREATE INDEX IF NOT EXISTS ix_org_invitations_profile
  ON fixmymedtech.org_invitations (profile_id, status);
