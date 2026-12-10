-- Minciencias category of a research group, loaded from the institutional file (TH-01).
-- 'not_applicable' states it explicitly; NULL means there is no information yet.
-- The column existed since 001 as free text that nothing wrote; normalize any value first.
UPDATE seedbed
SET minciencias_category = CASE
    WHEN upper(btrim(minciencias_category)) IN ('A1', 'A', 'B', 'C') THEN upper(btrim(minciencias_category))
    WHEN lower(atlas_unaccent(btrim(minciencias_category))) IN ('reconocido', 'recognized') THEN 'recognized'
    WHEN lower(atlas_unaccent(btrim(minciencias_category))) IN ('no aplica', 'not_applicable') THEN 'not_applicable'
    ELSE NULL
END
WHERE minciencias_category IS NOT NULL;

ALTER TABLE seedbed ADD CONSTRAINT seedbed_minciencias_category_check
    CHECK (minciencias_category IN ('A1', 'A', 'B', 'C', 'recognized', 'not_applicable'));
