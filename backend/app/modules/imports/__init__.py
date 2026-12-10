"""Initial load of seedbed records from a CSV file (TH-01).

Proposed format, until the Vicedecanatura delivers the real file: UTF-8 CSV separated by commas or
semicolons, with a header row. Column names (any order; extra columns are ignored):

    name*, area*, research_group*, director_email*, research_lines*, acronym, department,
    director_name, presentation, requirements, col_code, kind, minciencias_category

Columns marked * are required: every record needs at least one research line. `area` must be one of the 15 catalog areas. `kind` is `seedbed` or
`research_group` (absent: new records are semilleros, existing ones keep their kind).
`minciencias_category` is A1, A, B, C, Reconocido or No aplica (also `recognized`, `not_applicable`);
an empty cell means no information, and a file without the column keeps each record's category. `research_lines`
separates several lines with "|". `col_code` (institutional registration code) is the key that
matches a record on a later load; without it the record is matched by name. Phone and WhatsApp are
never read from the file.
"""
