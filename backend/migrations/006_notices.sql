-- 006: call alerts (HU-13, HU-14) and the reminder of unanswered applications (HU-22).

-- A student asks to be told when a seedbed opens its next call. One active alert per student and
-- seedbed; it is spent when the email is queued. Deleting the profile deletes the rows.
CREATE TABLE call_alert (
    id           uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id      uuid NOT NULL REFERENCES app_user (id),
    seedbed_id   uuid NOT NULL REFERENCES seedbed (id),
    -- The notices consent that backs the alert.
    consent_id   uuid NOT NULL REFERENCES consent (id),
    created_at   timestamptz NOT NULL DEFAULT now(),
    notified_at  timestamptz,
    cancelled_at timestamptz
);

CREATE UNIQUE INDEX call_alert_one_active
    ON call_alert (user_id, seedbed_id) WHERE notified_at IS NULL AND cancelled_at IS NULL;
CREATE INDEX call_alert_pending_idx
    ON call_alert (seedbed_id) WHERE notified_at IS NULL AND cancelled_at IS NULL;

ALTER TABLE application ADD COLUMN reminder_sent_at timestamptz;

CREATE INDEX application_reminder_due_idx
    ON application (submitted_at) WHERE status IN ('submitted', 'in_review') AND reminder_sent_at IS NULL;
