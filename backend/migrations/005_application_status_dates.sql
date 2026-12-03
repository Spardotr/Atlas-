-- 005: date of the last status change (HU-23) and response time of applications (HU-27).
-- Safe while the previous version is running: the new column has a default.

ALTER TABLE application ADD COLUMN status_changed_at timestamptz NOT NULL DEFAULT now();

-- The backfill is not a change made by anyone: keep it out of change_log.
ALTER TABLE application DISABLE TRIGGER application_change_log;
UPDATE application SET status_changed_at = coalesce(decided_at, submitted_at);
ALTER TABLE application ENABLE TRIGGER application_change_log;

-- KPI-1 and KRI 1: per month of submission (Bogotá), last six months.
--   on time   decided within 48 hours
--   late      decided later, still undecided after 48 hours, or withdrawn after 48 hours
--   (neither) under 48 hours old, or withdrawn before completing them
CREATE VIEW analytics.application_response_time AS
WITH answer AS (
    SELECT
        date_trunc('month', a.submitted_at AT TIME ZONE 'America/Bogota')::date AS month,
        CASE
            WHEN a.status IN ('accepted', 'rejected') THEN a.decided_at <= a.submitted_at + interval '48 hours'
            WHEN a.status = 'withdrawn' AND a.status_changed_at <= a.submitted_at + interval '48 hours' THEN NULL
            WHEN a.status = 'withdrawn' THEN false
            WHEN now() > a.submitted_at + interval '48 hours' THEN false
        END AS on_time
    FROM application a
)
SELECT
    month,
    count(*) FILTER (WHERE on_time)     AS on_time,
    count(*) FILTER (WHERE NOT on_time) AS late,
    count(on_time)                      AS measured
FROM answer
WHERE month >= (date_trunc('month', now() AT TIME ZONE 'America/Bogota') - interval '5 months')::date
GROUP BY month;
