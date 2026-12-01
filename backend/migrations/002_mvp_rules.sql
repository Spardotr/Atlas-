-- 002: rules decided after the initial schema (team decisions of 2026-12-01).

-- Accent-insensitive search (HU-02). unaccent() is STABLE; this wrapper pins the dictionary so it
-- can be used in indexes and comparisons.
CREATE FUNCTION atlas_unaccent(text) RETURNS text
LANGUAGE sql IMMUTABLE PARALLEL SAFE STRICT
AS $$ SELECT public.unaccent('public.unaccent'::regdictionary, $1) $$;

CREATE INDEX seedbed_search_name_idx ON seedbed (lower(atlas_unaccent(name)));

-- Fields the director edited (HU-30). A new import (TH-01) does not overwrite them.
ALTER TABLE seedbed ADD COLUMN director_edited_fields text[] NOT NULL DEFAULT '{}';

-- Institutional registration code: the import key when the file provides it.
CREATE UNIQUE INDEX seedbed_col_code_key ON seedbed (col_code) WHERE col_code IS NOT NULL;

-- One active application per student and call; after a withdrawal or a rejection the student may
-- apply again (Módulo IV).
CREATE UNIQUE INDEX application_one_active_per_call
    ON application (call_id, student_id)
    WHERE status IN ('submitted', 'in_review', 'accepted');

-- Deleting a profile clears the free-text answers of the student's applications (HU-35); the
-- service still requires availability when an application is submitted.
ALTER TABLE application ALTER COLUMN availability DROP NOT NULL;

-- One valid consent per user and purpose: accepting again returns the valid one.
CREATE UNIQUE INDEX consent_one_valid_per_purpose ON consent (user_id, purpose) WHERE revoked_at IS NULL;

-- Application numbers ATL-<year>-0001, consecutive per year. The counter row is locked by the
-- transaction that submits the application, so numbers are not skipped on rollback.
CREATE TABLE application_number_counter (
    year       smallint PRIMARY KEY,
    last_value integer NOT NULL CHECK (last_value > 0)
);

CREATE FUNCTION next_application_number(p_year integer) RETURNS text
LANGUAGE plpgsql AS $$
DECLARE
    n integer;
BEGIN
    INSERT INTO application_number_counter AS counter (year, last_value)
    VALUES (p_year, 1)
    ON CONFLICT (year) DO UPDATE SET last_value = counter.last_value + 1
    RETURNING last_value INTO n;
    RETURN format('ATL-%s-%s', p_year, CASE WHEN n < 10000 THEN lpad(n::text, 4, '0') ELSE n::text END);
END;
$$;
