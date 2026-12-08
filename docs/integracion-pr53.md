# Integración del PR #53

`origin/main` (`51f1b17`) se integró en `feature/metas-dashboard` a partir de `6b8c95b), dentro de `data/feature-metas-dashboard`.

## Resolución

- El tablero y los gráficos reciben el período activo. Se conservaron las atenciones resueltas, los compromisos pendientes y prioritarios, los usuarios activos en perfiles autorizados y las vistas de cumplimiento por perfil.
- El cálculo usa las acreditaciones de actividades por período y funcionario, además de la fecha de ejecución para registros heredados. Las atenciones se imputan a su período de ingreso y los compromisos a su período operativo, incluido el destino de un traspaso. Se conservaron las asignaciones, el ajuste por ausencias, la deduplicación y el tope del 120 %. Los gráficos incorporan las aprobaciones previas al inicio calendario del período activado y las de días inhábiles.
- El cierre registra el resultado de metas después de vincular las tareas antiguas y antes de mover los pendientes. Así, el cierre conserva el resultado de origen, registra el traspaso y activa el destino en la misma transacción.
- El menú desplegable **Metas y resultados** convive con el panel de **Mantenedores** y sus fijaciones de escritorio. El menú móvil, el foco al pulsar Escape y la vuelta a la pantalla actual al cambiar el período se verificaron en Edge.

## Migraciones

Se mantienen los nombres y las dependencias de las migraciones ya publicadas. Los nombres completos distinguen los dos archivos 0022 y los dos 0023.

| Origen | Cadena |
| --- | --- |
| `main` | `0022_traspasos_periodos` → `0023_revision_actividades`, con `sgr_core.0019_period_activated_at` |
| `feature/metas-dashboard` | `0022_asignaciones_metas` → `0023_resultados_metas_cerrados` |
| Integración | [`0024_merge_metas_periodos`](../operaciones/migrations/0024_merge_metas_periodos.py) tiene ambas 0023 como dependencias. Su lista de operaciones está vacía. |

| Base SQLite aislada | Resultado |
| --- | --- |
| Instalación nueva | Se aplicaron las dos cadenas y la 0024. |
| Esquema previo de `main` | Tras aplicar hasta `0023_revision_actividades`, se agregaron las dos migraciones de metas y la 0024. |
| Copia de la base ficticia de `feature/metas-dashboard` | Se agregaron las migraciones de períodos y revisión. Se conservaron cuatro asignaciones y el resultado cerrado de 78,75 %. Se reconstruyeron dos traspasos del historial. |

`makemigrations --check --dry-run` informó que no había modificaciones de esquema pendientes. `migrate --check` terminó correctamente en las tres bases y la 0024 quedó como única hoja de `operaciones`.

## Regresión y evidencias del navegador

Pasaron **634 pruebas de regresión en 64,154 s** con SQLite y Channels en memoria. Los **7 casos de navegador** se ejecutaron en Microsoft Edge 158.0.4370.61 con cuentas y registros ficticios. Los perfiles se verificaron sobre el trimestre Oct-Dic 2026.

| Verificación | Resultado observado |
| --- | --- |
| Administrador | Seis delegaciones, estado del período y acceso a asignaciones. [Captura](evidencias-integracion-pr53/dashboard-administrador.png) |
| Coordinador | Tres delegaciones autorizadas. El acceso a asignaciones con el perfil base respondió 403. [Captura](evidencias-integracion-pr53/dashboard-coordinador.png) |
| Delegado | Trece filas del equipo. El acceso a asignaciones con el perfil base respondió 403. [Captura](evidencias-integracion-pr53/dashboard-delegado.png) |
| Funcionario | Seis ítems personales y sección de compromisos propios. El acceso a asignaciones respondió 403. [Captura](evidencias-integracion-pr53/dashboard-funcionario.png) |
| Navegación | Persistieron las fijaciones de escritorio al recargar. A 320 px, Escape cerró el menú y devolvió el foco. [Escritorio](evidencias-integracion-pr53/navegacion-escritorio.png) · [Móvil](evidencias-integracion-pr53/navegacion-movil.png) |
| Período y gráficos | El selector global cambió el período sin salir de Metas. El gráfico de avance se abrió desde Inicio con el período elegido. [Selector](evidencias-integracion-pr53/selector-global.png) · [Gráfico](evidencias-integracion-pr53/graficos.png) |

La [salida de Edge](evidencias-integracion-pr53/resultados.json) contiene las comprobaciones registradas. La validación de esquema y datos se realizó con SQLite.
