# EV4-CN-01 · Formato de evidencia en Agenda

**Clasificación final: error de diseño del caso de prueba.** El 10 de diciembre de 2026, un integrante del proyecto confirmó que la regla de negocio de Agenda admite exclusivamente fotografías JPEG y PNG. Esta confirmación está registrada en la conversación del proyecto. La evidencia disponible no acredita una aprobación formal de la Municipalidad. CN-08 asignaba al PDF una expectativa de aceptación contraria a la regla confirmada. EV4-CN-01 se cierra como incidencia del plan.

## Trazabilidad del requisito y del cambio

| Fuente examinada | Lo que permite establecer |
| --- | --- |
| [Decisiones de Unidad 3](../decisiones_unidad3.md#matriz-y-validación) | La síntesis versionada de la guía y el correo de coordinación indica que solo lo validado suma y que en Agenda se aprueba, rechaza o pide corrección. En la síntesis disponible no se fija el formato de esos archivos. |
| Referencia RF-013 / CA-02 en `EvidenceValidateView` | El comentario de implementación describe quién revisa y qué se registra en la decisión. Es una referencia secundaria al requisito. [Vista de revisión](../../portal/agenda_views.py#L291) |
| Primera implementación versionada, `06e7af4` | La plantilla aceptaba `.pdf,.jpg,.jpeg,.png,.webp`, el formulario heredaba el campo de archivo del modelo y `test_subir_evidencia_guarda_con_codigo_de_tarea` esperaba guardar un PDF. Esto demuestra el contrato del software de esa versión. |
| Cambio de comportamiento, `1ba8c0a` | La plantilla cambió a «Subir foto (máx. 2 MB)» y JPEG/PNG, `EvidenceForm` pasó a `ImageField` y la aprobación pasó a exigir imagen y código de actividad. En el mismo commit, la prueba de carga sustituyó el PDF por PNG. La descripción del commit documenta mejoras generales de KPI, navegación y períodos, sin adjuntar una aprobación municipal del cambio de formato. |
| Línea base evaluada, `9522aab` | Conserva la restricción de foto para Agenda. El campo de adjunto de **Atenciones** y el respaldo formal de **Cumplimiento** son flujos distintos: en ellos el validador de adjuntos admite PDF. [Modelos](../../operaciones/models.py#L446) · [Validador de adjuntos](../../portal/validators.py#L211) |
| Evidencia en Edge del 10 de diciembre de 2026 | El PDF sintético fue rechazado y la actividad quedó sin ese archivo. Un PNG de control se guardó y el revisor lo validó. [Rechazo del PDF](evidencias/caja-negra-20261210T150143889117Z/CN-08-pdf-rechazado.png) · [PNG aprobado](evidencias/caja-negra-20261210T150143889117Z/CN-08-control-png-validado.png) |

La revisión inicial abarcó los documentos versionados, los commits donde nació y cambió la carga, el código y los resultados ejecutados. La confirmación del integrante resolvió la duda sobre el formato aplicable a las pruebas de esta evaluación.

## Conservación de la evidencia y revisión del plan

- **Plan inicial.** Se conserva íntegro, con el PDF como entrada positiva original. [Plan inicial](plan-de-pruebas-inicial.md)
- **Resultado original.** CN-08 conserva su estado **Fallido** contra aquella expectativa. La reclasificación se registra en este documento y el resultado original queda como evidencia histórica. [Informe original](resultados/caja-negra-20261210T150143889117Z/informe.md) · [JSON original](resultados/caja-negra-20261210T150143889117Z/informe.json)
- **Plan vigente.** La revisión 2 conserva el identificador CN-08 y comprueba la carga y validación de JPEG y PNG y el rechazo de PDF en una actividad separada. [Plan revisado](plan-de-pruebas.md#cn-08--actividad-con-evidencia)
- **Verificación.** El caso revisado aprobó en la ejecución individual y en la suite completa de Edge del 10 de diciembre de 2026. El PDF fue rechazado sin archivo adjunto ni acción de revisión. JPEG y PNG quedaron validados. [Resultado individual](resultados/caja-negra-20261210T153254907261Z/informe.md) · [Resultado de la suite](resultados/caja-negra-20261210T153336195235Z/informe.md#cn-08--actividad-con-evidencia)

### Comandos de verificación histórica

```powershell
git show 06e7af4:portal/templates/portal/agenda.html
git show 06e7af4:portal/tests/test_agenda.py
git show 1ba8c0a -- portal/agenda_views.py portal/templates/portal/agenda.html portal/tests/test_agenda.py
```
