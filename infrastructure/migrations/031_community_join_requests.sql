-- 031_community_join_requests.sql
-- Requests to join the community, sent from the public /join page.
--
-- No account is created: the person tells us who they are, and a member of
-- the team contacts them by email. The team follows the request up in
-- SQLAdmin (status: new → contacted → accepted / declined).
--
-- Not to be confused with fixmymedtech.join_requests, which are requests from
-- an existing user to join an organization.
--
-- Idempotent: safe to re-run.

CREATE TABLE IF NOT EXISTS fixmymedtech.community_join_requests (
    id               UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    full_name        TEXT NOT NULL,
    email            TEXT NOT NULL,
    country          TEXT NOT NULL,
    city             TEXT NOT NULL,
    kind             TEXT NOT NULL DEFAULT 'other',
    organisation     TEXT,
    country_trained  TEXT,
    motivation       TEXT,
    heard_from       TEXT,
    ref              TEXT,            -- ?ref=<username> of the member who shared the link
    lang             TEXT,
    contact_ok       BOOLEAN NOT NULL DEFAULT FALSE,
    status           TEXT NOT NULL DEFAULT 'new',
    notes            TEXT,            -- the team's own notes
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT community_join_requests_kind_check
        CHECK (kind IN ('engineer', 'student', 'clinician', 'other')),
    CONSTRAINT community_join_requests_status_check
        CHECK (status IN ('new', 'contacted', 'accepted', 'declined'))
);

CREATE INDEX IF NOT EXISTS ix_community_join_requests_email
    ON fixmymedtech.community_join_requests (lower(email));

CREATE INDEX IF NOT EXISTS ix_community_join_requests_status
    ON fixmymedtech.community_join_requests (status, created_at DESC);
