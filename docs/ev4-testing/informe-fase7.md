# SGR EV4 · Informe consolidado de fase 7

Rama `feature/ev4-testing`. Commit exclusivo de la corrección **`be5c8bd81b786e81bd030d3a4e86064f31a8c344`**. Base de comparación `9522aab928e3f68cb24c686d4cd7680dab7a353e`. Las pruebas y la documentación de la ampliación permanecen como cambios locales. Edge WebDriver, Django, SQLite en memoria y datos ficticios respaldan los resultados.

## Retest y alcance

| Ejecución sobre el commit corregido | Resultado | Duración | Evidencia |
| --- | --- | ---: | --- |
| Selenium, matriz original revisada | 10/10 aprobados | 91,319 s | [Markdown](resultados/caja-negra-20261210T171527186625Z/informe.md) · [JSON](resultados/caja-negra-20261210T171527186625Z/informe.json) |
| Django, casos focales | 10/10 casos, 14/14 métodos | 9,610 s | [Markdown](resultados/caja-blanca-20261210T171543220535Z/informe.md) · [JSON](resultados/caja-blanca-20261210T171543220535Z/informe.json) · [Log](resultados/caja-blanca-20261210T171543220535Z/django.log) |
| Regresión Django completa | 639/639 sin fallos, errores ni omisiones | 106,301 s | [Markdown](resultados/regresion-django-20261210T171610231066Z/informe.md) · [Log](resultados/regresion-django-20261210T171610231066Z/django.log) · [Cobertura](resultados/regresion-django-20261210T171610231066Z/cobertura-global.json) |
| Regresión complementaria de metas | MD-01 a MD-04 aprobados, incluidas resoluciones de escritorio | 47,526 s | [Markdown](resultados/regresion-metas-20261210T171658886462Z/informe.md) · [JSON](resultados/regresion-metas-20261210T171658886462Z/informe.json) |
| Ampliación de seguridad Django | SEG-01, SEG-03, SEG-04, SEG-05 aprobados en 6/6 métodos | 8,750 s | [Markdown](resultados/seguridad-django-20261210T171527329085Z/informe.md) · [JSON de cobertura](resultados/seguridad-django-20261210T171527329085Z/informe.json) · [Log](resultados/seguridad-django-20261210T171527329085Z/django.log) |
| Ampliación de seguridad Edge | SEG-02 aprobado | 12,169 s | [Markdown](resultados/caja-negra-20261210T171442017166Z/informe.md) · [JSON](resultados/caja-negra-20261210T171442017166Z/informe.json) |

**MD-R01:** a 320 px con códigos largos, el documento pasó de 329 a 320 px. El borde del botón de perfil pasó de 329,39 a 312 px. Los escenarios con códigos cortos y largos pasaron a 320 y 390 px, y también a 1024 y 1440 px nominales. Se verificó el uso de sus controles. [Causa y comparación antes/después](correccion-md-01-fase7.md) · [Defectos históricos, residual e incidencia del plan](registro-defectos-fase7.md)

## Seguridad y cobertura

La búsqueda trató las entradas de prueba como texto y conservó el alcance y los registros. Edge conservó el marcador inocuo como texto sin crear un nodo HTML. El quinto intento incorrecto activó el bloqueo y la credencial válida tampoco abrió sesión mientras estuvo vigente. Agenda rechazó el PDF identificado como JPG y mantuvo sin cambios el almacenamiento y las entidades. El servicio volvió a responder después del 404 y mantuvo el registro con la publicación en tiempo real simulada como fallida. No se identificaron defectos de producto en estos cinco escenarios. Las comprobaciones son locales y de alcance acotado. [Anexo definido antes de ejecutar](ampliacion-seguridad-fase7.md)

| Medición | Líneas | Ramas |
| --- | ---: | ---: |
| Caja blanca focal, 18 funciones del SGR | 190/232 · 81,90 % | 60/94 · 63,83 % |
| Seguridad Django, 7 funciones del SGR | 50/76 · 65,79 % | 17/30 · 56,67 % |
| Aplicación, regresión global | 7.255/8.159 · 88,92 % | 1.725/2.320 · 74,35 % |

El inventario contra la línea base identifica **626 métodos preexistentes sin cambios, 8 modificados y 5 nuevos**. SEG-02 y los escenarios de regresión visual se ejecutan con Selenium, fuera del conteo Django. [Inventario y técnicas](inventario-django-fase7.md) · [Ramas pendientes y metas propuestas](cobertura-fase7.md) · [Evidencia exacta por caso](matriz-evidencias-fase7.csv)

## Jornadas reales y desviaciones

| Jornada o hito | Registro real del 10 de diciembre de 2026 |
| --- | --- |
| J1 y J2 · Plan y entorno | Se conservan las dos versiones del plan original y la conectividad local de las fases anteriores. |
| J3 y J4 · Matrices originales | En las primeras fases, J4 precedió a J3 por el orden de autorizaciones. En la fase 7 se reejecutaron las matrices y se conservaron los resultados anteriores. |
| 17:11 UTC · Reproducción | Se registró 329 px con código largo a 320 px. La primera medición ampliada también señaló diferencias de 15 px nominales por la barra de escritorio. Se corrigió el criterio del automatizador para usar el ancho disponible. |
| 17:14:12 UTC · Commit | Se registró la corrección de CSS y plantilla en el commit exclusivo. La verificación inicial posterior al cambio precedió al commit. |
| 17:14–17:15 UTC · Seguridad focal | La primera aserción de SEG-04 buscó un mensaje traducido en HTML sin leer su codificación de mensajes. Se ajustó la aserción para usar el contexto de Django. La repetición pasó junto con los demás casos de seguridad. La lógica de validación de Agenda permaneció intacta. |
| 17:15–17:17 UTC · Retests y regresión | Se iniciaron las ejecuciones finales Selenium, caja blanca, regresión completa y regresión complementaria. Las marcas exactas y duraciones están en los informes. |

Los registros indican ejecución técnica automatizada. La asignación formal de responsables y la evaluación con la pauta oficial siguen pendientes. La regla de CN-08 se registra como confirmación de un integrante del proyecto. [Trazabilidad de CN-08](hallazgo-ev4-cn-01.md)

## Reproducción presencial

```powershell
.\.venv\Scripts\python.exe -B tests/selenium/run_black_box.py --regresion-metas --visible
.\.venv\Scripts\python.exe -B tests/selenium/run_black_box.py --case SEG-02 --visible
.\.venv\Scripts\python.exe -B tests/django/run_white_box.py --seguridad
.\.venv\Scripts\python.exe -B tests/selenium/run_black_box.py
.\.venv\Scripts\python.exe -B tests/django/run_white_box.py
.\.venv\Scripts\python.exe -B tests/django/run_white_box.py --regresion
```
