# Auditoría inicial de metas, asignaciones y dashboards

Base revisada: `origin/main` en `cfdae0a`. El trabajo se realiza en un árbol separado.

| Requisito | Implementación en la base | Trabajo de esta rama |
| --- | --- | --- |
| Metas e ítems | `InstitutionalGoal`, `MeasurementItem` y `Achievement` en `sgr_core`; gestión en Django Admin. `PositionItemGoal` tiene edición conjunta de ítems y ponderadores por cargo y trimestre, copia del período anterior y excepción auditada a la suma del 100 %. | Incorporar CRUD institucional al portal y reforzar la validación y protección de períodos cerrados. |
| Asignaciones | Las metas de matriz se heredan del cargo actual del funcionario. La base ya impide repetir cargo, ítem y período. | Permitir fijar la matriz para uno o varios funcionarios con alcance territorial e idempotencia. |
| Cálculo | `operaciones/calculos.py` aplica ausencias, evidencia, contacto, aprobación de atenciones, límite diario de siete, semáforo, tope por ítem y modificadores por comentarios. | Unificar la selección de metas, proteger el resultado cerrado y aplicar el tope global después de los modificadores. |
| Dashboards | Inicio y Reportes consultan el motor de cumplimiento. Ya hay selector global de período y selector territorial. | Agregar comparación de delegaciones autorizadas, resultados para el delegado y detalle propio para el funcionario. |
| Historial | El editor de matrices bloquea un período cerrado. El resultado se recalcula con datos vivos, incluido el cargo actual. | Conservar una captura de los resultados producidos al cerrar. |
| Pruebas | Cobertura existente de metas, períodos, alcance, cálculo, Inicio y reportes en `portal/tests`. Migraciones previas de metas y permisos en `sgr_core/migrations`. | Ampliar cobertura de las operaciones y fronteras nuevas y registrar la regresión. |

Se usará la lectura existente de atenciones, actividades, agenda y tubos. Las escrituras quedarán en los modelos de metas, asignaciones y resultados.
