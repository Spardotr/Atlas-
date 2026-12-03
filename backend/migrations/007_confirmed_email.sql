-- 007: when a person proved with Google that the address is theirs. Addresses that nobody confirmed
-- (demo data, imported directors, development sign-in) stay null: EMAIL_RECIPIENT_MODE=confirmed
-- never writes to them.
ALTER TABLE app_user ADD COLUMN email_confirmed_at timestamptz;
