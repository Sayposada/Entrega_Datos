# Arquitectura

```
Fuentes autorizadas ──► adaptadores ──► pipeline (validar, asignar comuna, agregar) ──► base de datos
 ECV (xlsx)                                                                              │
 MEData hurtos (csv)                                                                     ▼
 Ofertas (KML/CSV/feed)                                     controles de calidad ──► build_site_data ──► datos_mvp.json ──► web
```

## Principios
1. **Todo sale de la base.** El JSON de la página se genera con `build_site_data`; nada se escribe a mano.
2. **Cada fuente es un módulo.** Agregar una fuente de ofertas es agregar un adaptador (`adapters/`) y una entrada en `config/sources.json`. El contrato está en `adapters/base.py`.
3. **Trazabilidad.** Cada corrida queda en la tabla `corrida` (filas leídas, válidas, descartadas y motivo). Cada fuente guarda licencia, estado de cumplimiento, fecha de corte y última carga.
4. **Mínimo de datos.** De seguridad solo se guardan agregados. De ofertas, solo datos del inmueble.
5. **Falla antes de publicar.** `quality_checks` detiene el pipeline si faltan comunas o geometrías, si el año de referencia no está completo, si demasiados hechos no tienen comuna o si no hay ofertas.

## Datos
- **ECV:** factor FEH para preguntas de hogar y FEP para personas; n mínimo 30 por celda; margen de error al 95 % aproximado con muestreo aleatorio simple (como declara la ficha técnica). Las comunas son el nivel más bajo con muestra; los barrios no se publican.
- **Seguridad:** tasa por 10.000 habitantes = casos del año de referencia / población estimada de la ECV. El año de referencia es el último con datos en diciembre.
- **Ofertas:** validación (valor, área, coherencia valor/área, coordenadas), comuna por punto en polígono, vigencia (`primera_vez`, `ultima_vez`, `activa`).

## Cómo escala
| Necesidad | Cambio |
|---|---|
| Más ofertas / varias fuentes | Más adaptadores; PostgreSQL + PostGIS en lugar de SQLite |
| Actualización frecuente | Programar `make ofertas` (plantilla en `.github/workflows/refresh.yml`) |
| Miles de usuarios | Servir `datos_mvp.json` desde un CDN o una API de solo lectura; la página ya funciona sin backend |
| Nivel barrio | Requiere datos con representatividad (otras fuentes o ampliar muestra); no se infiere de la ECV |
| Otras ciudades | Cambiar `config/sources.json`, geometría y diccionario; el modelo de datos es el mismo |
| Series en el tiempo | `ecv_resultado` y `seguridad_agregado` ya tienen año; falta cargar ediciones anteriores de la ECV |

## Límites conocidos
- Los polígonos de comunas son **aproximados** (derivados de hechos georreferenciados) mientras no se cargue el GeoJSON oficial en `data/raw/geo/comunas.geojson`. Con el oficial, la asignación de comuna de las ofertas pasa a ser exacta.
- La tasa de hechos usa población de 2025 sobre hechos de otro año: es una aproximación.
- Las barras de seguridad describen la comuna, no la cuadra ni el inmueble.

## Flujo de documentos de inmobiliarias
```
CSV/XLSX ──mapeo de columnas──┐
PDF/HTML/URL ─texto─Gemini────┤→ pipeline.extract_docs → JSON (esquema común) → adaptador json_extractor
                              │      ubicar: coordenadas → (Nominatim opcional) → centro de barrio
                              └→ validate() (venta/arriendo) → comuna por polígono → oferta (operacion, precision_ubicacion)
                                                                          → build_site_data → página (filtro venta/arriendo, seguridad por comuna)
```
La página repite la misma validación en el navegador para quien sube un archivo sin pasar por el servidor (`normOffer`, mismas reglas que `ingest_offers.validate`); la búsqueda por barrio de la página es exacta o por prefijo, la de Python además acepta nombres parecidos.
