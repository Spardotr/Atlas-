-- Five more thematic areas for the connected catalog, from the real data (Hermes groups and semilleros).
-- The prototype keeps its original ten: the frontend only offers the new ones in API mode.
ALTER TABLE seedbed DROP CONSTRAINT seedbed_area_check;
ALTER TABLE seedbed ADD CONSTRAINT seedbed_area_check CHECK (area IN (
    'Inteligencia artificial',
    'Robótica y control',
    'Ingeniería de software',
    'Redes y telecomunicaciones',
    'Energía y sostenibilidad',
    'Bioingeniería',
    'Ciencia de datos',
    'Electrónica',
    'Materiales',
    'Estructuras y construcción',
    'Agroindustria y biosistemas',
    'Ambiente y recursos hídricos',
    'Procesos químicos y bioprocesos',
    'Educación y divulgación científica',
    'Gestión industrial y logística'
));
