-- 003: read model for the indicators (HU-24, HU-25, HU-26).
-- Views only: always current, no refresh job. They never expose names, emails or free text.

CREATE SCHEMA analytics;

-- One row per application. authorized_at_submission is true when the backing consent was valid
-- at the moment the application was submitted (HU-26).
CREATE VIEW analytics.application_fact AS
SELECT
    a.id           AS application_id,
    c.term         AS term,
    c.seedbed_id   AS seedbed_id,
    a.status       AS status,
    a.submitted_at AS submitted_at,
    a.decided_at   AS decided_at,
    (con.granted_at <= a.submitted_at
        AND (con.revoked_at IS NULL OR con.revoked_at > a.submitted_at)) AS authorized_at_submission
FROM application a
JOIN open_call c ON c.id = a.call_id
JOIN consent con ON con.id = a.consent_id;

-- One row per seedbed record (HU-25).
CREATE VIEW analytics.seedbed_record AS
SELECT
    s.id            AS seedbed_id,
    s.area          AS area,
    s.department    AS department,
    s.record_status AS record_status,
    s.verified_at   AS verified_at,
    s.updated_at    AS updated_at
FROM seedbed s;
