# Fuentes de datos y estado

## En uso
| Fuente | Estado | Nota |
|---|---|---|
| ECV 2025 (Alcaldía, DAP): microdatos, diccionario y ficha técnica | Abierta | Verificar la licencia vigente en MEData al publicar |
| Hurtos y extorsión (MEData) | Abierta | Los archivos cargados llegan hasta 2023-11-30. Ver "Seguridad 2025" abajo |
| Ofertas de venta 2022 (capa My Maps, formato KML) | **Licencia por confirmar** | Tiene el formato de los mapas de ofertas del Observatorio Inmobiliario de Medellín (OIME), que publica capas por año de captura. Confirmar origen y condiciones de uso con la Secretaría de Gestión y Control Territorial |

## Seguridad 2025
Los archivos de MEData cargados terminan en nov-2023, así que el año de referencia es 2022. Para pasar a 2025:
1. Descargar o solicitar a la Secretaría de Seguridad las versiones actualizadas de los mismos conjuntos (hurto a persona, moto, carro, residencia, establecimiento comercial y extorsión), con las mismas columnas.
2. Dejarlos en `data/raw/seguridad/` y correr `make seguridad`. El pipeline toma el último año completo.
3. La Alcaldía publica además balances delictivos semanales de 2025 en PDF. Podrían servir para contraste, pero no se verificó que traigan desglose por comuna ni son microdatos: no se cargan automáticamente.

## Ofertas "en vivo": qué sí y qué no
- **Airbnb** es alquiler de corta estancia, no vivienda de compra ni arriendo permanente. No ofrece una API pública abierta y sus condiciones de uso restringen la extracción automatizada. Este proyecto no la hace.
- **Mi Casa Ya** es un programa de subsidio del Gobierno nacional, no un portal de ofertas. Puede aportar la lista de proyectos de vivienda de interés social elegibles; conviene pedirla como dato abierto al Ministerio.
- **Portales inmobiliarios** (Metrocuadrado, Fincaraíz, Ciencuadras, Properati y similares): sus condiciones de uso suelen prohibir la extracción automatizada. La vía correcta es un **convenio o una API oficial**; ahí se implementa `adapters/feed_licenciado.py`.
- **Fuentes oficiales candidatas** (por verificar formato y licencia): capas de ofertas del OIME de años más recientes; el listado de proyectos de vivienda en enajenación que publica la Alcaldía (Decreto 1077 de 2015); catastro.
- **Carga manual:** cualquier persona puede subir un KML o CSV en la página; queda solo en su navegador.

## Qué le pedimos a la Alcaldía
1. GeoJSON oficial de comunas y corregimientos (GeoMedellín).
2. MEData de hurtos y extorsión 2024-2025 con el mismo esquema.
3. Capas o archivo de ofertas del OIME más recientes, con licencia explícita.
4. Reglas de uso para integrar ofertas de portales (convenio).

## Ofertas aportadas por inmobiliarias (documentos o bases propias)
Fuente `inmobiliarias_docs` (`config/sources.json`, adaptador `json_extractor`). Una inmobiliaria entrega su base (CSV/XLSX) o un documento (PDF, página web, texto) y el equipo lo convierte con `python -m pipeline.extract_docs`; el JSON queda en `data/raw/ofertas/extraidas/` y `make ofertas` lo valida y lo carga. También se puede subir directo en la página (se queda en el navegador de quien lo sube, sin pasar por el servidor).

| Formato | Cómo se lee | ¿Sale algo del servidor? |
|---|---|---|
| CSV / XLSX | Mapeo determinista de columnas (barrio, precio o canon, área, tipo, operación, observaciones). Las columnas de contacto no se leen. | No |
| PDF / HTML / texto / URL | Texto troceado (18.000 caracteres con solape) y modelo Gemini con salida JSON. Requiere `GEMINI_API_KEY` en el servidor. | Sí: el texto del documento va a la API de Google |
| Ubicación | 1) coordenadas del documento, 2) opcional Nominatim (`--nominatim`, envía la dirección a un tercero), 3) centro del barrio derivado de MEData. | Solo con `--nominatim` |

Reglas: la comuna que traiga el documento o devuelva el modelo se descarta y se asigna por coordenadas; lo ubicado por barrio queda con `precision_ubicacion = 'barrio'` y la página lo marca como ubicación aproximada; teléfonos y correos se reemplazan por `[tel]` / `[correo]` antes de guardar. Validación igual que para cualquier fuente (venta: valor y valor por m²; arriendo: canon mensual entre $200.000 y $30 millones y canon por m² entre $3.000 y $150.000; área mínima 10 m²).

Estado de las pruebas: el mapeo de tablas, la ubicación por barrio, el troceado, la limpieza de datos personales y la validación están probados. **La llamada a Gemini no se pudo probar** (sin clave ni acceso a internet en el entorno de desarrollo): se probó con un modelo simulado que devuelve JSON. Probar con 2 o 3 PDF reales de la inmobiliaria antes de confiar en la extracción, y revisar una muestra a mano.
