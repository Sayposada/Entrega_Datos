-- Esquema de la base de datos "Vivir seguro Medellín".
-- SQLite para el MVP; las mismas tablas migran a PostgreSQL/PostGIS sin cambios de fondo
-- (lat/lon -> geometry(Point,4326), geojson -> geometry(MultiPolygon,4326)).

CREATE TABLE IF NOT EXISTS fuente (
  id TEXT PRIMARY KEY,               -- p.ej. 'ecv_2025', 'medata_hurtos', 'oime_ofertas'
  nombre TEXT NOT NULL,
  tipo TEXT NOT NULL,                -- calidad_de_vida | seguridad | ofertas | geografia
  url TEXT,
  licencia TEXT,                     -- licencia o condiciones de uso verificadas
  cumplimiento TEXT NOT NULL,        -- 'abierta' | 'permiso_requerido' | 'no_automatizar'
  fecha_corte TEXT,                  -- ISO: último dato disponible en la fuente
  cargada_en TEXT                    -- ISO: última carga exitosa
);

CREATE TABLE IF NOT EXISTS comuna (
  codigo INTEGER PRIMARY KEY,        -- 1-16 comunas; 50,60,70,80,90 corregimientos (variable A.7 de la ECV)
  nombre TEXT NOT NULL,
  tipo TEXT NOT NULL,                -- Comuna | Corregimiento
  hogares_muestra INTEGER, personas_muestra INTEGER,
  hogares_estimados INTEGER, personas_estimadas INTEGER,
  geojson TEXT                       -- MultiPolygon en lon/lat (WGS84)
);

-- Calidad de vida (ECV)
CREATE TABLE IF NOT EXISTS ecv_indicador (
  id TEXT PRIMARY KEY, tema TEXT NOT NULL, nombre TEXT NOT NULL,
  variables TEXT, unidad_de_analisis TEXT, cuenta_como_bueno TEXT, preguntas TEXT
);
CREATE TABLE IF NOT EXISTS ecv_resultado (
  indicador_id TEXT NOT NULL REFERENCES ecv_indicador(id),
  comuna INTEGER NOT NULL,           -- 0 = total Medellín
  grupo TEXT NOT NULL,               -- Todos | Estratos 1-2 | Estratos 3-4 | Estratos 5-6
  anio INTEGER NOT NULL,
  valor REAL,                        -- % ponderado (0-100); NULL si n < 30
  n INTEGER NOT NULL,
  margen_error_95 REAL,
  confiabilidad TEXT NOT NULL,       -- insuficiente | media | alta
  PRIMARY KEY (indicador_id, comuna, grupo, anio)
);

-- Seguridad: solo agregados (no se almacenan datos de víctimas)
CREATE TABLE IF NOT EXISTS seguridad_agregado (
  anio INTEGER NOT NULL, mes INTEGER NOT NULL,
  comuna INTEGER NOT NULL,           -- 0 = sin comuna en el registro original
  tipo TEXT NOT NULL,                -- persona | moto | carro | residencia | comercio | extorsion
  casos INTEGER NOT NULL,
  PRIMARY KEY (anio, mes, comuna, tipo)
);

-- Ofertas de vivienda
CREATE TABLE IF NOT EXISTS oferta (
  fuente_id TEXT NOT NULL REFERENCES fuente(id),
  id_externo TEXT NOT NULL,
  tipo TEXT NOT NULL, estado TEXT, barrio TEXT,
  comuna INTEGER, estrato INTEGER,
  area_m2 REAL NOT NULL, valor REAL NOT NULL, valor_m2 REAL NOT NULL,
  lat REAL NOT NULL, lon REAL NOT NULL,
  operacion TEXT NOT NULL DEFAULT 'venta',   -- venta | arriendo (en arriendo, valor = canon mensual)
  precision_ubicacion TEXT NOT NULL DEFAULT 'exacta',  -- exacta | barrio (centroide del barrio)
  fecha_captura TEXT,                -- fecha que declara la fuente
  primera_vez TEXT NOT NULL,         -- primera corrida en que apareció
  ultima_vez TEXT NOT NULL,          -- última corrida en que apareció
  activa INTEGER NOT NULL DEFAULT 1, -- 0 si ya no aparece en la última corrida de su fuente
  PRIMARY KEY (fuente_id, id_externo)
);
CREATE INDEX IF NOT EXISTS ix_oferta_comuna ON oferta(comuna, tipo, activa);

-- Bitácora de cada corrida del pipeline (trazabilidad y auditoría)
CREATE TABLE IF NOT EXISTS corrida (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  fuente_id TEXT, paso TEXT NOT NULL,
  inicio TEXT NOT NULL, fin TEXT,
  filas_leidas INTEGER, filas_validas INTEGER, filas_descartadas INTEGER,
  notas TEXT
);

-- Centroides de barrio (derivados de hechos georreferenciados de MEData; sirven para ubicar ofertas sin coordenadas)
CREATE TABLE IF NOT EXISTS barrio_centroide (
  nombre_norm TEXT NOT NULL, comuna INTEGER NOT NULL, nombre TEXT NOT NULL,
  lat REAL NOT NULL, lon REAL NOT NULL, n INTEGER NOT NULL,
  PRIMARY KEY (nombre_norm, comuna)
);
