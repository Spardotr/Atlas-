-- Talks and student works of a record, published by its director (decision of 9 December 2026).
-- The product table exists since 001 as an extension table that nothing wrote; it gains the fields
-- the record shows. Student names are published only with the director's confirmation that the
-- authors agreed (authors_public), as phones are.
ALTER TABLE product
    ADD COLUMN venue          text,
    ADD COLUMN authors        text,
    ADD COLUMN authors_public boolean NOT NULL DEFAULT false,
    ADD COLUMN updated_at     timestamptz NOT NULL DEFAULT now();

ALTER TABLE product ALTER COLUMN product_type SET NOT NULL;
ALTER TABLE product ALTER COLUMN year SET NOT NULL;

ALTER TABLE product
    ADD CONSTRAINT product_type_check
        CHECK (product_type IN ('talk', 'poster', 'article', 'thesis', 'software', 'other')),
    ADD CONSTRAINT product_url_check CHECK (url ~ '^https?://[^\s]+$'),
    ADD CONSTRAINT product_authors_public_check CHECK (NOT authors_public OR authors IS NOT NULL);

CREATE INDEX product_seedbed_year_idx ON product (seedbed_id, year DESC);
DROP INDEX product_seedbed_idx;

-- Authors are personal data: they never reach change_log.
CREATE TRIGGER product_change_log
    AFTER INSERT OR UPDATE OR DELETE ON product
    FOR EACH ROW EXECUTE FUNCTION record_change('authors', 'extra');
