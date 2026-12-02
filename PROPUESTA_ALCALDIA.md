# Propuesta para la Alcaldía de Medellín

## Problema
Quien busca dónde vivir o invertir suele decidir con el precio y con la reputación de un barrio. Eso repite los mismos sectores (Laureles, El Poblado) y deja el debate de seguridad en titulares. Mientras tanto, la Alcaldía produce información valiosa (ECV, MEData, OIME) que casi nadie cruza.

## Propuesta
Una plataforma pública que cruza **calidad de vida, percepción y registros de seguridad, y oferta de vivienda** por comuna, con reglas claras de lectura (contexto, no alarma). El MVP ya funciona con datos de la propia Alcaldía.

## A quién sirve
| Usuario | Qué gana |
|---|---|
| Familias que buscan vivienda (compra o arriendo) | Decidir con información de cómo se vive, no solo del precio; descubrir comunas que no estaban en su radar |
| Programas de vivienda (VIS, subsidios) | Ver el contexto de los proyectos elegibles junto a calidad de vida y servicios |
| Planeación y Seguridad | Un tablero para comparar percepción y registros por comuna, y ver dónde no coinciden |
| Inversionistas pequeños | Contexto más allá de la rentabilidad; menos sesgo hacia las mismas zonas |
| Periodismo y academia | Datos abiertos reutilizables y trazables |

## Usos concretos para la Alcaldía
1. **Orientación ciudadana:** publicar la herramienta en el portal de datos abiertos o en la plataforma de vivienda.
2. **Seguimiento de brechas:** comparar, por comuna, percepción de seguridad y hechos registrados, y revisar con Seguridad dónde divergen.
3. **Priorización territorial:** cruzar servicios, entorno y movilidad con la oferta de vivienda nueva para orientar dónde conviene promover vivienda.
4. **Transparencia de datos:** cada indicador explica de qué pregunta sale, cómo se calcula y qué tan confiable es.

## Plan por fases
| Fase | Alcance | Resultado |
|---|---|---|
| 0. Piloto (hoy) | ECV 2025, hechos hasta 2023, ofertas 2022; página con mapa, buscador y comparador | Demostración con datos reales |
| 1. Datos oficiales | GeoJSON oficial, hechos 2024-2025, ofertas recientes del OIME con licencia | Capa de seguridad al día y asignación de comuna exacta |
| 2. Ofertas vigentes | Convenio con uno o más portales o API oficial; adaptador `feed_licenciado` | Ofertas con vigencia (activas/inactivas) |
| 3. Producción | PostgreSQL/PostGIS, API de solo lectura, actualización programada, monitoreo | Servicio estable con acuerdos de nivel de servicio |
| 4. Ampliación | Series de tiempo (ediciones previas de la ECV), arriendo, otras ciudades del Área Metropolitana | Cobertura regional |

## Indicadores de éxito (a definir con la Alcaldía)
- Uso: visitas, búsquedas completadas, comparaciones copiadas.
- Diversidad: cuánta de la búsqueda se hace en comunas distintas a las habituales.
- Calidad de datos: actualidad de cada capa, porcentaje de celdas con muestra suficiente, ofertas vigentes.
- Confianza: encuesta breve de comprensión de las barras de seguridad.

## Lo que se necesita de la Alcaldía
GeoJSON oficial de comunas; hechos de seguridad 2024-2025 con el mismo esquema; capas de ofertas del OIME con licencia explícita; reglas para integrar ofertas de portales; un equipo responsable de la plataforma y una revisión de lenguaje con Planeación y Seguridad (ver `GOBERNANZA.md`).

## Qué NO promete esta propuesta
No mide la seguridad de una cuadra ni de un inmueble, no reemplaza una visita ni asesoría de vivienda, y no clasifica barrios por peligrosidad.
