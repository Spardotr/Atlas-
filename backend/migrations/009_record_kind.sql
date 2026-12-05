-- A record is either a semillero or a research group (Hermes). Groups are listed in the catalog but
-- have no calls, and they do not count in the semillero indicators.
ALTER TABLE seedbed
    ADD COLUMN kind text NOT NULL DEFAULT 'seedbed' CHECK (kind IN ('seedbed', 'research_group'));

CREATE OR REPLACE VIEW analytics.seedbed_record AS
SELECT
    s.id            AS seedbed_id,
    s.area          AS area,
    s.department    AS department,
    s.record_status AS record_status,
    s.verified_at   AS verified_at,
    s.updated_at    AS updated_at
FROM seedbed s
WHERE s.kind = 'seedbed';
