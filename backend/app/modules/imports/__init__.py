"""Initial load of seedbed records from a CSV file (TH-01).

Proposed format, until the Vicedecanatura delivers the real file: UTF-8 CSV separated by commas or
semicolons, with a header row. Column names (any order; extra columns are ignored):

    name*, area*, research_group*, director_email*, acronym, department, director_name,
    presentation, requirements, research_lines, col_code

Columns marked * are required. `area` must be one of the 10 catalog areas. `research_lines`
separates several lines with "|". `col_code` (institutional registration code) is the key that
matches a record on a later load; without it the record is matched by name. Phone and WhatsApp are
never read from the file.
"""
