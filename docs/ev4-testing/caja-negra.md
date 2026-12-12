# EV4 · Ejecución de caja negra

## Alcance y entorno

La ejecución implementa CN-01 a CN-10 del [plan conservado](plan-de-pruebas-inicial.md). Edge WebDriver realiza las acciones contra las páginas del SGR. Django prepara únicamente las precondiciones con datos ficticios. Los resultados se comprueban en Edge mediante URL, HTTP de navegación, textos, atributos visibles y controles de la interfaz.

El servidor Django de pruebas se inicia y se detiene desde el ejecutor, escucha en `127.0.0.1` y utiliza un puerto local asignado por el sistema. La suite usa una SQLite en memoria. Django limpia su estado entre casos y cada caso prepara su propio escenario, limpia la caché y usa un perfil nuevo de Edge. Los archivos de prueba y el almacenamiento de medios se separan por ejecución y caso. La hoja de estilos y los scripts locales se sirven desde el SGR. Los diálogos de la aplicación usan SweetAlert2 desde el CDN definido por su plantilla, por lo que los casos que dependen de esos diálogos requieren acceso a ese recurso. Un fallo de acceso identificado a ese recurso se registra como bloqueo de entorno.

## Comandos para la demostración

Desde la raíz del árbol `feature/ev4-testing`, con el entorno virtual de la [fase 3](entorno-selenium.md):

```powershell
# Ejecutar CN-01 a CN-10 con Edge visible
.\.venv\Scripts\python.exe -B tests/selenium/run_black_box.py --visible

# Ejecutar solo CN-01 con Edge visible
.\.venv\Scripts\python.exe -B tests/selenium/run_black_box.py --case CN-01 --visible

# Comprobar JPEG, PNG y rechazo de PDF en Agenda
.\.venv\Scripts\python.exe -B tests/selenium/run_black_box.py --case CN-08 --visible
```

Omitir `--visible` para ejecutar sin ventana. Se puede repetir `--case` para seleccionar varios casos. No se requiere iniciar `runserver` ni cargar la base de la fase 3. El navegador se cierra después de cada caso. El ejecutor imprime las rutas de los artefactos y devuelve un código de salida distinto de cero cuando hay fallos o bloqueos. Una ejecución posterior crea otro directorio y conserva los intentos anteriores.

## Seguridad cubierta

| Propiedad | Casos de esta ejecución |
| --- | --- |
| Confidencialidad y OWASP A07:2025 | CN-01, CN-02 y CN-10 comprueban autenticación válida, rechazo de una clave incorrecta y terminación de sesión. |
| Confidencialidad y OWASP A01:2025 | CN-03 y CN-04 comprueban permisos por rol y ámbito de delegación. CN-07 y CN-08 ejercitan perfiles autorizados en escrituras y revisión como parte del recorrido funcional. |
| Integridad | CN-05 y CN-06 comprueban el alta única y el rechazo de datos inválidos. CN-07 a CN-09 comprueban la meta asignada, su evidencia y la consistencia de la consulta por período. |
| Disponibilidad | El acceso y las consultas se observaron durante los recorridos con el servidor en funcionamiento. La tolerancia a fallos de Redis corresponde a CB-10 y queda pendiente. |

## Incidencias de los intentos previos

| Casos | Clasificación tras revisar el intento y reejecutar | Ajuste aplicado al automatizador |
| --- | --- | --- |
| CN-03 y CN-10 | Script. La interfaz esperaba que se confirmara el diálogo de cierre de sesión. | El recorrido confirma «Cerrar sesión» antes de comprobar el formulario de acceso. |
| CN-05 y CN-06 | Preparación del script. El nombre ficticio incluía un dígito y el formulario lo rechazó. | Se usaron nombres válidos de prueba. En CN-06 se cerró el diálogo para revisar el error junto a la descripción. |
| CN-08, primer intento | Script. La fecha ingresada por teclado no coincidió con el valor esperado del control. | Se usó el orden día, mes y año mostrado por Edge. Esto permitió registrar la actividad y comprobar el rechazo del PDF. |

- [Primer intento completo · Markdown](resultados/caja-negra-20261210T145752928611Z/informe.md) · [JSON](resultados/caja-negra-20261210T145752928611Z/informe.json).
- [Reejecución focalizada de cinco casos · Markdown](resultados/caja-negra-20261210T150008921569Z/informe.md) · [JSON](resultados/caja-negra-20261210T150008921569Z/informe.json).
- [Comprobación posterior de la ejecución individual de CN-01 · Aprobado](resultados/caja-negra-20261210T150311537759Z/informe.md).

## Cumplimiento del cronograma

Las jornadas del plan son relativas y carecen de fechas calendario acordadas. La tabla registra las fechas respaldadas por artefactos y el estado de cada jornada al cierre de esta fase. La asignación de integrantes y la revisión académica siguen pendientes.

| Jornada planificada | Fecha real acreditada | Cumplimiento observado | Evidencia |
| --- | --- | --- | --- |
| J1 · Revisión del plan | Plan inicial conservado antes de la prueba del 10 dic. 2026 | Plan y criterios disponibles. La aprobación formal del equipo no figura en la evidencia. | [Plan inicial](plan-de-pruebas-inicial.md) |
| J2 · Preparación de entorno | 10 dic. 2026 | Completada. Prueba de conectividad aprobada a las 14:46:15 UTC. | [Resultado de conectividad](resultados/smoke-login-20261210T144615963949Z.json) |
| J3 · Caja blanca | Pendiente | 0/10 casos de esta fase del plan evaluados. | [Matriz](plan-de-pruebas.md#8-matriz-de-casos) |
| J4 · Caja negra | 10 dic. 2026 | 10/10 ejecutados y 9/10 aprobados en el plan inicial. 10/10 aprobados tras revisar CN-08. | [Ejecución original](resultados/caja-negra-20261210T150143889117Z/informe.md) · [Revisión 2](resultados/caja-negra-20261210T153336195235Z/informe.md) |
| J5 · Revisión e informe | 10 dic. 2026 | Incidencia reclasificada y balance de la matriz actualizado con evidencias de ambas técnicas. | [Cierre técnico](cierre-ev4.md) |

## Evidencia de la ejecución original

La ejecución completa comenzó el 10 de diciembre de 2026 a las 15:01:43 UTC y duró 77,625 s incluida la preparación del entorno y su cierre. Se ejecutaron los diez casos, con nueve aprobados, uno fallido y cero bloqueados. La ejecución conserva 25 capturas. El fallo de CN-08 corresponde al PDF previsto por el plan inicial. El control posterior con un PNG mostró que el respaldo fotográfico pasó de «Sin validar» a «Validada».

La regla confirmada para Agenda limita los formatos a JPEG y PNG. El fallo original quedó reclasificado como error de diseño del caso. [Dictamen de EV4-CN-01](hallazgo-ev4-cn-01.md)

- [Informe completo en Markdown](resultados/caja-negra-20261210T150143889117Z/informe.md).
- [Registro completo en JSON](resultados/caja-negra-20261210T150143889117Z/informe.json).
- [Capturas por caso](evidencias/caja-negra-20261210T150143889117Z/).

## Revisión 2 · CN-08

El ejecutor usa el plan vigente y registra su huella SHA-256 junto a la del plan inicial. En la reejecución individual, JPEG y PNG se guardaron y pasaron de «Sin validar» a «Validada» con un revisor distinto del funcionario. El PDF se rechazó y su actividad quedó sin adjunto ni opción de revisión. [Plan vigente](plan-de-pruebas.md#cn-08--actividad-con-evidencia) · [Informe individual](resultados/caja-negra-20261210T153254907261Z/informe.md) · [JSON individual](resultados/caja-negra-20261210T153254907261Z/informe.json)

La suite completa de la revisión 2 comenzó a las 15:33:36 UTC del 10 de diciembre de 2026. Pasaron **10/10 casos** en **82,967 s**, con cero fallos, cero bloqueos y 27 capturas. Esta reejecución acredita la matriz Selenium vigente y el intento original permanece disponible. [Markdown](resultados/caja-negra-20261210T153336195235Z/informe.md) · [JSON](resultados/caja-negra-20261210T153336195235Z/informe.json) · [Cierre consolidado](cierre-ev4.md)
