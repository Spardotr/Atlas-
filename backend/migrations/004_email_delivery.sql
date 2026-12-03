-- 004: real email delivery (phase 9). Adds what the worker needs to deliver through a provider.
-- Safe while the previous version is running: the new columns have defaults.

ALTER TABLE outbox_email
    -- 'notices' emails need a valid notices consent when they are sent (HU-36).
    ADD COLUMN purpose text NOT NULL DEFAULT 'application' CHECK (purpose IN ('application', 'notices')),
    ADD COLUMN provider_message_id text,
    -- Deleting a profile erases the address and keeps the row (HU-35).
    ALTER COLUMN recipient DROP NOT NULL,
    DROP CONSTRAINT outbox_email_status_check,
    ADD CONSTRAINT outbox_email_status_check
        CHECK (status IN ('pending', 'sent', 'failed', 'skipped', 'cancelled')),
    ADD CONSTRAINT outbox_email_pending_has_recipient CHECK (status <> 'pending' OR recipient IS NOT NULL);
