# Registro consolidado de defectos · EV4

Las severidades y prioridades de los registros históricos son una valoración técnica retrospectiva para esta entrega. El commit histórico completo es `6b8c95baf7540f2baba3f87b2c557c4be5d10096`. La corrección residual se aplicó en `be5c8bd81b786e81bd030d3a4e86064f31a8c344`.

| ID y origen | Severidad / prioridad | Reproducción y esperado | Observado anterior | Estado, commit y retest |
| --- | --- | --- | --- | --- |
| D-01 · Histórico · MD-01 | Media / alta | Abrir Inicio en vista estrecha. El documento debe caber y los controles deben ser accesibles. | El informe histórico midió 427 px a 320 y 453 px a 390. El perfil se recortaba. | Corregido históricamente en `6b8c95b`. Se detectó la variante residual MD-R01 el 10/12. [Antes histórico](../evidencias-metas-dashboard/movil-antes-320.png) |
| D-02 · Histórico · MD-02 | Media / media | Abrir alta y asignación de metas en móvil. Los campos deben quedar dentro de la tarjeta. | Descripción, cargo y funcionario desbordaban la tarjeta. | Cerrado en `6b8c95b`. Retest a 320, 390 y 768 px. [Verificación](resultados/regresion-metas-20261210T171658886462Z/informe.md#md-02--controles-de-formularios) |
| D-03 · Histórico · MD-03 | Media / media | Consultar Cumplimiento como funcionario y administrador. El resumen debe corresponder al alcance. | Se rotulaba el resultado personal como puntaje del equipo. | Cerrado en `6b8c95b`. Detalle personal y resumen municipal verificados. [Retest](resultados/regresion-metas-20261210T171658886462Z/informe.md#md-03--rótulo-del-cumplimiento-personal) |
| D-04 · Histórico · MD-04 | Media / media | Consultar períodos en Inicio. El texto y el KPI deben reflejar los registros abiertos con prioridad del período y mostrar el enlace cuando hay tubos activos. | El texto atribuía los registros sistemáticamente a un trimestre anterior. | Cerrado en `6b8c95b`. Retest en período en curso y cerrado. [Verificación](resultados/regresion-metas-20261210T171658886462Z/informe.md#md-04--rótulo-de-registros-prioritarios) |
| MD-R01 · Residual detectado el 10/12 · MD-01 | Media / alta | Como administrador, cargar una delegación de código largo en la lista y abrir Inicio a 320 px. Se espera `scrollWidth <= clientWidth` y acceso a todos los controles. | A 320 px el documento midió 329 px y el extremo del perfil alcanzó 329,39 px. | Cerrado en `be5c8bd`. Retest móvil y escritorio con códigos cortos y largos, incluyendo cambios de contexto. [Antes y causa](correccion-md-01-fase7.md) · [Retest](resultados/regresion-metas-20261210T171658886462Z/informe.md#md-01--cabecera-estrecha) |
| EV4-CN-01 · Incidencia del plan · CN-08 original | No aplica / corregida en el plan | Intentar cargar un PDF. Con la regla confirmada, el resultado esperado es rechazo. | El SGR lo rechazó, frente a la expectativa errónea del plan inicial. | Cerrada como error de diseño. Revisión 2 y revalidación de JPEG, PNG y PDF. [Regla y evidencia](hallazgo-ev4-cn-01.md) |

## Requisitos no funcionales, correspondencia

| RNF definido como trazabilidad técnica | Caso | Correspondencia con el plan |
| --- | --- | --- |
| RNF-R01 · Cabecera responsiva y operable | MD-01 | Contexto de delegación y período usado por RS-03/CN-04 y RF-06/CN-09. |
| RNF-R02 · Formularios adaptables | MD-02 | Extiende la comprobación visual de RF-04/CN-07. |
| RNF-I01 · Claridad del cumplimiento según el perfil | MD-03 | Complementa RF-06/CN-09. La limitación al alcance del perfil se relaciona con RS-02/CB-01. |
| RNF-I02 · Claridad y consistencia del indicador de prioridades | MD-04 | Complementa RF-06/CN-09 al consultar períodos. El histórico de cierre tiene su comprobación propia en RF-12/CB-07. |

Los RNF son identificadores de trazabilidad de esta ampliación. 
