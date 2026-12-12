# EV4 · Cierre técnico de ejecución

- **Base del SGR:** `9522aab928e3f68cb24c686d4cd7680dab7a353e`.
- **Plan aplicado para el balance:** [Revisión 2](plan-de-pruebas.md).
- **Fecha de cierre técnico:** 10 de diciembre de 2026.

## Resultados consolidados

| Ejecución | Resultado | Duración total | Evidencia |
| --- | --- | ---: | --- |
| Caja negra original | 9/10 aprobados. CN-08 falló frente a la expectativa original sobre PDF. | 77,625 s | [Informe original](resultados/caja-negra-20261210T150143889117Z/informe.md) |
| CN-08 revisado, individual | 1/1 aprobado. JPEG y PNG validados, PDF rechazado. | 20,780 s | [Informe individual](resultados/caja-negra-20261210T153254907261Z/informe.md) · [JSON](resultados/caja-negra-20261210T153254907261Z/informe.json) |
| Caja negra, revisión 2 | 10/10 aprobados, cero fallos y cero bloqueos. 27 capturas. | 82,967 s | [Informe Selenium](resultados/caja-negra-20261210T153336195235Z/informe.md) · [JSON](resultados/caja-negra-20261210T153336195235Z/informe.json) |
| Caja blanca | 10/10 casos aprobados, respaldados por 14 métodos Django. | 7,267 s | [Informe focal](resultados/caja-blanca-20261210T151833497821Z/informe.md) · [JSON](resultados/caja-blanca-20261210T151833497821Z/informe.json) |
| Regresión Django | 636/636 pruebas aprobadas en la fase 5. Se conserva la medición porque en la fase 6 solo cambió la automatización Selenium y la documentación. | 80,462 s | [Informe de regresión](resultados/regresion-django-20261210T151854756470Z/informe.md) · [Cobertura global](resultados/regresion-django-20261210T151854756470Z/cobertura-global.json) |

El balance técnico de la revisión vigente es **20/20 casos ejecutados y aprobados**. El control de acceso, la ausencia de escritura sin token, los límites de cumplimiento, el histórico y la continuidad ante fallo simulado de Redis quedaron verificados por los casos previstos. La regresión Django alcanzó **88,92 % de líneas** y **74,35 % de ramas**. El balance conserva por separado los intentos históricos y los resultados de la revisión.

## EV4-CN-01

Incidencia cerrada como **error de diseño del caso de prueba**. La regla confirmada admite exclusivamente JPEG y PNG en Agenda. La primera prueba esperaba aceptar un PDF. En la revisión, las dos fotos se guardaron en actividades separadas, se mostraron como «Sin validar» y un revisor distinto las dejó «Validada». El PDF mostró un mensaje de rechazo y su actividad quedó «Sin evidencia», sin enlace ni acción de revisión. [Dictamen](hallazgo-ev4-cn-01.md) · [JPEG validada](evidencias/caja-negra-20261210T153336195235Z/CN-08-jpeg-validada.png) · [PNG validada](evidencias/caja-negra-20261210T153336195235Z/CN-08-png-validada.png) · [PDF rechazado](evidencias/caja-negra-20261210T153336195235Z/CN-08-pdf-rechazado.png)

## Trazabilidad y cronograma

J1 y J2 conservaron el plan base y documentaron el entorno. J4 se ejecutó antes de J3 según las autorizaciones recibidas. En J5 se completó la revisión técnica del formato el 10 de diciembre de 2026, con una verificación puntual a las **15:32:54 UTC** y la reejecución completa de Selenium a las **15:33:36 UTC**. La revisión académica y el registro de responsables del equipo siguen pendientes. [Cronograma por jornada](caja-blanca.md#cumplimiento-del-cronograma)

El [plan inicial](plan-de-pruebas-inicial.md) conserva el SHA-256 `ccbb55fb6869cc471548be2fc05bc292cd9e2fee504aa7e58407c1de0417565f`. La [revisión 2](plan-de-pruebas.md) ejecutada tiene SHA-256 `f617285a013d4174ad565d517a405a3ef3cb7e28cf466aef93fca65415cb816a`. Las pruebas usaron datos ficticios y la configuración aislada de EV4.

## Demostración

Ejecutar desde la raíz de `feature/ev4-testing`:

```powershell
.\.venv\Scripts\python.exe -B tests/selenium/run_black_box.py --case CN-08 --visible
.\.venv\Scripts\python.exe -B tests/selenium/run_black_box.py --visible
.\.venv\Scripts\python.exe -B tests/django/run_white_box.py
.\.venv\Scripts\python.exe -B tests/django/run_white_box.py --regresion
```
