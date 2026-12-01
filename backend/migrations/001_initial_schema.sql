-- 001: initial schema of the Atlas MVP.
--   MVP tables:       app_user, seedbed, research_line, open_call, consent, application
--   Support tables:   outbox_email, audit_event, change_log
--   Extension tables: member, project, product, classification (not exposed by the MVP API)

CREATE EXTENSION IF NOT EXISTS unaccent;

-- Rejects UPDATE, DELETE or TRUNCATE on rows that are legal evidence or history.
CREATE FUNCTION reject_modification() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION '% is not allowed on table %', TG_OP, TG_TABLE_NAME
        USING ERRCODE = 'restrict_violation';
END;
$$;

-- People ---------------------------------------------------------------------------------------

CREATE TABLE app_user (
    id                uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    email             text UNIQUE,
    full_name         text,
    program           text,
    semester          smallint CHECK (semester BETWEEN 1 AND 20),
    role              text NOT NULL DEFAULT 'student'
                      CHECK (role IN ('student', 'director', 'vice_dean')),
    adult_declared_at timestamptz,
    deleted_at        timestamptz,
    created_at        timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT app_user_email_lowercase CHECK (email = lower(email)),
    -- Deleting a profile anonymizes the row: the email is cleared, the id stays for legal records.
    CONSTRAINT app_user_email_required CHECK (email IS NOT NULL OR deleted_at IS NOT NULL)
);

-- Catalog --------------------------------------------------------------------------------------

CREATE TABLE seedbed (
    id                     uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    acronym                text,
    name                   text NOT NULL CHECK (btrim(name) <> ''),
    department             text,
    area                   text NOT NULL CHECK (area IN (
                               'Inteligencia artificial',
                               'Robótica y control',
                               'Ingeniería de software',
                               'Redes y telecomunicaciones',
                               'Energía y sostenibilidad',
                               'Bioingeniería',
                               'Ciencia de datos',
                               'Electrónica',
                               'Materiales',
                               'Estructuras y construcción'
                           )),
    research_group         text NOT NULL,
    presentation           text,
    requirements           text,
    director_name          text,
    -- Matches the director's institutional account on login, before any app_user exists.
    director_email         text NOT NULL CHECK (director_email = lower(director_email)),
    director_id            uuid REFERENCES app_user (id),
    record_status          text NOT NULL DEFAULT 'preloaded'
                           CHECK (record_status IN ('preloaded', 'verified')),
    verified_at            timestamptz,
    -- Set explicitly by the services when the content changes, never by a trigger: system updates
    -- (such as linking director_id) must not reset the "6 months without updates" indicator.
    updated_at             timestamptz NOT NULL DEFAULT now(),
    created_at             timestamptz NOT NULL DEFAULT now(),
    -- Contact data is published only if the director authorizes it.
    phone                  text,
    phone_public           boolean NOT NULL DEFAULT false,
    whatsapp               text,
    whatsapp_public        boolean NOT NULL DEFAULT false,
    extra                  jsonb NOT NULL DEFAULT '{}'::jsonb,
    -- Extension columns, loaded from institutional files and not exposed by the MVP API.
    col_code               text,
    un_status              text,
    scienti_status         text,
    minciencias_category   text,
    address                text,
    group_email            text,
    gruplac_url            text,
    website_url            text,
    strategic_focus        text,
    research_priorities    text,
    interdisciplinary_view text,
    CONSTRAINT seedbed_verified_has_date CHECK (record_status <> 'verified' OR verified_at IS NOT NULL)
);

CREATE INDEX seedbed_director_email_idx ON seedbed (director_email);
CREATE INDEX seedbed_director_id_idx ON seedbed (director_id);

CREATE TABLE research_line (
    id         uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    seedbed_id uuid NOT NULL REFERENCES seedbed (id) ON DELETE CASCADE,
    name       text NOT NULL CHECK (btrim(name) <> ''),
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (seedbed_id, name)
);

-- Calls ----------------------------------------------------------------------------------------

CREATE TABLE open_call (
    id         uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    seedbed_id uuid NOT NULL REFERENCES seedbed (id),
    term       text NOT NULL CHECK (term ~ '^[0-9]{4}-[12]$'),
    status     text NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'closed')),
    -- The call closes by itself at 23:59 (America/Bogota) of this date. Queries compute the
    -- effective status from it; status = 'closed' records an explicit or persisted closing.
    closes_on  date NOT NULL,
    seats      smallint NOT NULL CHECK (seats > 0),
    opened_at  timestamptz NOT NULL DEFAULT now(),
    closed_at  timestamptz,
    CONSTRAINT open_call_closed_at_matches_status CHECK ((status = 'closed') = (closed_at IS NOT NULL))
);

CREATE INDEX open_call_seedbed_idx ON open_call (seedbed_id);
-- At most one open call per seedbed.
CREATE UNIQUE INDEX open_call_one_open_per_seedbed ON open_call (seedbed_id) WHERE status = 'open';

-- Privacy --------------------------------------------------------------------------------------

CREATE TABLE consent (
    id             uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id        uuid NOT NULL REFERENCES app_user (id),
    purpose        text NOT NULL CHECK (purpose IN ('application', 'notices')),
    notice_version text NOT NULL CHECK (btrim(notice_version) <> ''),
    granted_at     timestamptz NOT NULL DEFAULT now(),
    revoked_at     timestamptz,
    CONSTRAINT consent_revoked_after_granted CHECK (revoked_at IS NULL OR revoked_at >= granted_at)
);

CREATE INDEX consent_user_idx ON consent (user_id);

-- Consents are legal evidence (Ley 1581 de 2012): revoking fills revoked_at, rows are never deleted.
CREATE TRIGGER consent_never_deleted
    BEFORE DELETE ON consent
    FOR EACH ROW EXECUTE FUNCTION reject_modification();
CREATE TRIGGER consent_never_truncated
    BEFORE TRUNCATE ON consent
    FOR EACH STATEMENT EXECUTE FUNCTION reject_modification();

-- Applications ---------------------------------------------------------------------------------

CREATE TABLE application (
    id           uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    number       text NOT NULL UNIQUE CHECK (number ~ '^ATL-[0-9]{4}-[0-9]{4,}$'),
    call_id      uuid NOT NULL REFERENCES open_call (id),
    student_id   uuid NOT NULL REFERENCES app_user (id),
    -- The consent that backs the application (purpose 'application').
    consent_id   uuid NOT NULL REFERENCES consent (id),
    availability text NOT NULL CHECK (btrim(availability) <> ''),
    motivation   text CHECK (char_length(motivation) <= 500),
    status       text NOT NULL DEFAULT 'submitted'
                 CHECK (status IN ('submitted', 'in_review', 'accepted', 'rejected', 'withdrawn')),
    submitted_at timestamptz NOT NULL DEFAULT now(),
    decided_at   timestamptz,
    decided_by   uuid REFERENCES app_user (id),
    CONSTRAINT application_decision_recorded
        CHECK (status NOT IN ('accepted', 'rejected') OR (decided_at IS NOT NULL AND decided_by IS NOT NULL))
);

CREATE INDEX application_call_idx ON application (call_id);
CREATE INDEX application_student_idx ON application (student_id);
CREATE INDEX application_consent_idx ON application (consent_id);

-- Support tables -------------------------------------------------------------------------------

CREATE TABLE outbox_email (
    id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    recipient       text NOT NULL,
    template        text NOT NULL,
    payload         jsonb NOT NULL DEFAULT '{}'::jsonb,
    status          text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'sent', 'failed')),
    attempts        smallint NOT NULL DEFAULT 0 CHECK (attempts >= 0),
    last_error      text,
    next_attempt_at timestamptz NOT NULL DEFAULT now(),
    created_at      timestamptz NOT NULL DEFAULT now(),
    sent_at         timestamptz
);

CREATE INDEX outbox_email_due_idx ON outbox_email (next_attempt_at) WHERE status = 'pending';

-- Decisions, revocations and deletions. The detail never holds names or emails.
CREATE TABLE audit_event (
    id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    actor_id    uuid REFERENCES app_user (id),
    action      text NOT NULL,
    entity      text NOT NULL,
    entity_id   uuid,
    detail      jsonb NOT NULL DEFAULT '{}'::jsonb,
    occurred_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX audit_event_entity_idx ON audit_event (entity, entity_id);
CREATE INDEX audit_event_actor_idx ON audit_event (actor_id);

CREATE TRIGGER audit_event_append_only
    BEFORE UPDATE OR DELETE ON audit_event
    FOR EACH ROW EXECUTE FUNCTION reject_modification();
CREATE TRIGGER audit_event_never_truncated
    BEFORE TRUNCATE ON audit_event
    FOR EACH STATEMENT EXECUTE FUNCTION reject_modification();

-- History of seedbed, open_call and application, filled by record_change(). Insert-only, and
-- without personal data so that it survives profile deletion.
CREATE TABLE change_log (
    id         bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    entity     text NOT NULL,
    entity_id  uuid NOT NULL,
    operation  text NOT NULL CHECK (operation IN ('INSERT', 'UPDATE', 'DELETE')),
    field      text,
    old_value  jsonb,
    new_value  jsonb,
    changed_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX change_log_entity_idx ON change_log (entity, entity_id, changed_at);

CREATE TRIGGER change_log_append_only
    BEFORE UPDATE OR DELETE ON change_log
    FOR EACH ROW EXECUTE FUNCTION reject_modification();
CREATE TRIGGER change_log_never_truncated
    BEFORE TRUNCATE ON change_log
    FOR EACH STATEMENT EXECUTE FUNCTION reject_modification();

-- One row per INSERT or DELETE, and one row per changed field on UPDATE.
-- Trigger arguments name the columns that must never reach change_log (personal data).
CREATE FUNCTION record_change() RETURNS trigger
LANGUAGE plpgsql AS $$
DECLARE
    excluded text[] := coalesce(TG_ARGV, '{}'::text[]);
    old_row  jsonb;
    new_row  jsonb;
BEGIN
    IF TG_OP = 'UPDATE' THEN
        old_row := to_jsonb(OLD) - excluded;
        new_row := to_jsonb(NEW) - excluded;
        INSERT INTO change_log (entity, entity_id, operation, field, old_value, new_value)
        SELECT TG_TABLE_NAME, NEW.id, TG_OP, changed.key, old_row -> changed.key, changed.value
        FROM jsonb_each(new_row) AS changed
        WHERE changed.value IS DISTINCT FROM old_row -> changed.key;
        RETURN NEW;
    ELSIF TG_OP = 'INSERT' THEN
        INSERT INTO change_log (entity, entity_id, operation) VALUES (TG_TABLE_NAME, NEW.id, TG_OP);
        RETURN NEW;
    END IF;
    INSERT INTO change_log (entity, entity_id, operation) VALUES (TG_TABLE_NAME, OLD.id, TG_OP);
    RETURN OLD;
END;
$$;

CREATE TRIGGER seedbed_change_log
    AFTER INSERT OR UPDATE OR DELETE ON seedbed
    FOR EACH ROW EXECUTE FUNCTION record_change(
        'director_name', 'director_email', 'director_id', 'phone', 'whatsapp', 'extra');
CREATE TRIGGER open_call_change_log
    AFTER INSERT OR UPDATE OR DELETE ON open_call
    FOR EACH ROW EXECUTE FUNCTION record_change();
CREATE TRIGGER application_change_log
    AFTER INSERT OR UPDATE OR DELETE ON application
    FOR EACH ROW EXECUTE FUNCTION record_change(
        'student_id', 'consent_id', 'decided_by', 'availability', 'motivation');

-- Extension tables -----------------------------------------------------------------------------
-- Ready for institutional data the MVP does not show yet. Few constraints on purpose: they exist
-- so the system can grow without migrations.

CREATE TABLE member (
    id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    seedbed_id  uuid NOT NULL REFERENCES seedbed (id) ON DELETE CASCADE,
    full_name   text NOT NULL,
    email       text,
    member_role text,
    joined_on   date,
    left_on     date,
    extra       jsonb NOT NULL DEFAULT '{}'::jsonb,
    created_at  timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX member_seedbed_idx ON member (seedbed_id);

CREATE TABLE project (
    id         uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    seedbed_id uuid NOT NULL REFERENCES seedbed (id) ON DELETE CASCADE,
    title      text NOT NULL,
    status     text,
    started_on date,
    ended_on   date,
    extra      jsonb NOT NULL DEFAULT '{}'::jsonb,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX project_seedbed_idx ON project (seedbed_id);

CREATE TABLE product (
    id           uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    seedbed_id   uuid NOT NULL REFERENCES seedbed (id) ON DELETE CASCADE,
    project_id   uuid REFERENCES project (id) ON DELETE SET NULL,
    title        text NOT NULL,
    product_type text,
    year         smallint,
    url          text,
    extra        jsonb NOT NULL DEFAULT '{}'::jsonb,
    created_at   timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX product_seedbed_idx ON product (seedbed_id);

-- Campus, department, study plans and OECD areas of a seedbed, one row per value.
CREATE TABLE classification (
    id         uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    seedbed_id uuid NOT NULL REFERENCES seedbed (id) ON DELETE CASCADE,
    scheme     text NOT NULL,
    code       text,
    label      text NOT NULL,
    extra      jsonb NOT NULL DEFAULT '{}'::jsonb,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (seedbed_id, scheme, label)
);
