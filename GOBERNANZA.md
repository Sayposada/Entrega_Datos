# Gobernanza de datos, ética y riesgos

## Cómo se presenta la seguridad
- **Dos medidas, no un puntaje.** Percepción de los hogares de la comuna (ECV) y hechos registrados por habitante (MEData). Cada una con su dirección explicada.
- **Contexto, no alarma.** Nunca se etiqueta una comuna o barrio como "peligroso". Las zonas de mucha afluencia (centro, comercio) llevan una advertencia: la tasa por residente se infla porque los hechos incluyen a personas que no viven allí.
- **Sin ranking.** El comparador ordena por afinidad con lo que la persona marcó como importante, y avisa cuando las diferencias son pequeñas.
- **Sin nivel barrio.** La ECV no es representativa por barrio; no se muestra.

## Privacidad
- De los hechos de seguridad solo se guardan conteos por mes, comuna y tipo. No se guardan edad, sexo, ocupación ni coordenadas de las víctimas (los CSV originales las traen; el pipeline las descarta).
- Las ofertas cargadas por una persona en la página no salen de su navegador.
- Revisar con la Alcaldía el tratamiento de datos personales (Ley 1581 de 2012) antes de integrar cualquier fuente con datos de personas.

## Riesgos y mitigación
| Riesgo | Mitigación |
|---|---|
| Estigmatizar barrios o comunas | Lenguaje de contexto, dos medidas separadas, sin ranking, sin nivel barrio, advertencias visibles |
| Efecto en precios o desplazamiento (gentrificación) | Evaluar con Planeación antes de publicar series en el tiempo; mostrar calidad de vida junto a seguridad |
| Subregistro de delitos | Se declara en la página; la percepción se muestra junto a los registros |
| Datos desactualizados | Fechas de corte visibles por capa; `quality_checks` falla si el año de referencia no está completo |
| Ofertas con licencia o condiciones de uso dudosas | Estado de cumplimiento por fuente en `config/sources.json`; el control de calidad avisa cuando una fuente requiere confirmar permiso |
| Muestras pequeñas | n mínimo 30; confiabilidad visible; margen de error en la ficha |
| Uso de la plataforma para discriminar (p. ej. por estrato) | El filtro por estrato describe indicadores de calidad de vida; no se exponen datos individuales |

## Roles propuestos
- **Dueño de los datos:** cada dependencia que publica su fuente (DAP, Secretaría de Seguridad, Gestión y Control Territorial).
- **Responsable de la plataforma:** equipo técnico a definir (p. ej. Secretaría de Innovación Digital).
- **Revisión periódica:** comité con Planeación, Seguridad y Vivienda sobre lenguaje, indicadores y cambios.

## Documentos de inmobiliarias y servicios de terceros
- **Autorización:** la inmobiliaria debe autorizar por escrito el uso de su base y, si se publica, la publicación. Hasta entonces la fuente queda como `permiso_requerido` y se usa solo como demostración.
- **Datos personales:** nombres de propietarios, teléfonos y correos no se extraen ni se guardan (el prompt lo prohíbe y un filtro los reemplaza). Las columnas de contacto de tablas no se leen.
- **Gemini:** el texto del documento se envía a la API de Google. Antes de usarlo con datos de clientes revisar los términos de uso de datos del plan (los planes gratuitos pueden permitir uso de los datos para mejorar productos; usar un plan de pago o con datos excluidos del entrenamiento si el documento no es público).
- **Clave de API:** solo como variable de entorno en el servidor. Nunca en la página web: una página estática no puede llamar a Gemini sin exponer la clave.
- **Nominatim (OpenStreetMap):** uso opcional, 1 consulta por segundo, `User-Agent` propio y caché; para volumen alto usar un geocodificador con contrato. Envía direcciones a un tercero.
- **Páginas web de terceros:** leer una URL ajena puede violar sus condiciones de uso; solo con permiso o si el sitio lo permite.
- **Uso con clientes:** la seguridad que se muestra es la de la comuna, no la del inmueble ni la cuadra, y es contexto, no una recomendación de compra o arriendo. La inmobiliaria no debe presentarla como garantía.
