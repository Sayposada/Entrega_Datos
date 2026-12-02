# Vivir seguro Medellín

Plataforma para que cualquier persona encuentre dónde vivir mirando **cómo se vive y qué se percibe** en cada comuna, no solo el precio del inmueble. Junta tres capas:

| Capa | Fuente | Qué aporta |
|---|---|---|
| Calidad de vida | Encuesta de Calidad de Vida 2025 (Alcaldía, DAP) | 41 indicadores por comuna: vivienda, entorno, movilidad, seguridad percibida, educación, salud, economía del hogar, bienestar |
| Seguridad registrada | Bases abiertas de MEData (hurtos y extorsión) | Hechos por 10.000 habitantes, por tipo y año, como contexto territorial |
| Ofertas de vivienda | Fuentes autorizadas (hoy: capa de ofertas 2022 del Observatorio Inmobiliario) | Precio por m², área y ubicación, filtrables por seguridad percibida y hechos registrados |

La página (`web/index.html`) muestra un mapa 3D por comuna, un buscador de ofertas con filtros de seguridad y un comparador de las comunas que más encajan con el perfil de cada persona. Presenta la seguridad como **dos barras separadas** (percepción de quienes viven allí; hechos registrados) en vez de un puntaje único, y no hace rankings de "las mejores comunas".

## Estado
MVP funcional con datos de la ECV 2025, hechos de seguridad hasta nov-2023 (año de referencia 2022) y ofertas de ene-may 2022. Los datos de seguridad se actualizan al dejar archivos nuevos de MEData en `data/raw/seguridad/`: el pipeline toma solo el último año completo. Las ofertas "en vivo" requieren una fuente autorizada; ver `docs/FUENTES.md`.

## Cómo está organizado
```
db/schema.sql            esquema de la base (SQLite; migra a PostgreSQL/PostGIS)
db/vivir_seguro.sqlite   base generada (solo agregados; sin datos de víctimas)
pipeline/                ingest_ecv, ingest_security, build_geometry, ingest_offers,
                         quality_checks, build_site_data, refresh (orquestador)
adapters/                un adaptador por fuente de ofertas (KML, CSV, feed licenciado)
config/sources.json      fuentes, licencia y estado de cumplimiento
web/                     página (index.html) + datos_mvp.json generado desde la base
tests/                   pruebas de validación, geografía y de la salida
docs/                    arquitectura, fuentes, gobernanza y propuesta para la Alcaldía
```

## Uso
```bash
pip install -r requirements.txt
# dejar los archivos en data/raw/{ecv,seguridad,ofertas,geo}  (ver docs/FUENTES.md)
make all        # ECV -> seguridad -> geometría -> ofertas -> controles de calidad -> web/datos_mvp.json
make test
make serve      # http://localhost:8000
```
Para actualizar solo ofertas o solo seguridad: `make ofertas`, `make seguridad`.

## Lo que NO hace (a propósito)
- No extrae datos de Airbnb ni de portales inmobiliarios sin autorización. El adaptador `feed_licenciado` es una plantilla sin implementar, a activar solo con convenio.
- No guarda datos de víctimas ni direcciones de hechos: solo conteos por mes, comuna y tipo.
- No califica barrios como "peligrosos" ni entrega rankings.

## Para inmobiliarias: subir su base y filtrar a sus clientes por seguridad
1. **En la página:** Mapa por comuna → Capas y filtros → "Agregar ofertas de una inmobiliaria". Acepta CSV (columnas barrio, precio o canon, área, tipo, operación; latitud y longitud opcionales), el JSON de `pipeline.extract_docs` y KML. Si no hay coordenadas, la oferta se ubica en el centro de su barrio (ubicación aproximada, marcada). Ejemplo ficticio: `docs/ejemplos/inmobiliaria_ejemplo_FICTICIO.csv`.
2. **Buscar ofertas:** filtro Venta / Arriendo, precio o canon máximo, área, estrato, % de hogares que se sienten seguros y hechos registrados; **Copiar resultados con su seguridad** deja una tabla lista para Excel o para enviar al cliente.
3. **PDF, páginas web o texto:** `make extraer ARCHIVO=catalogo.pdf OPER=arriendo` (necesita `GEMINI_API_KEY` en el servidor). Luego `make ofertas` para dejarlo en la base. Ver `docs/FUENTES.md` y `docs/GOBERNANZA.md` (datos que salen a terceros).
