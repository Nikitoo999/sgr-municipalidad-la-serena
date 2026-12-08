# Validación de metas, asignaciones y dashboards

Rama `feature/metas-dashboard`, creada desde `origin/main` en `cfdae0a`. La [auditoría inicial](auditoria-metas-dashboard.md) inventaría los componentes reutilizados y los requisitos pendientes de la base.

## Comportamiento validado

- El plan institucional permite crear, consultar, editar y desactivar metas. Los indicadores validan objetivos desde 0,01 y las ponderaciones aceptan de 0 a 100 %. El período y la delegación quedan fijados al crear la meta. Una meta con tareas activas sigue disponible para conservar el acceso a esas tareas.
- La matriz por cargo conserva la exigencia de sumar 100 % o registrar una excepción con motivo. Emergencia (`MTX05`) admite cero. Los ceros heredados conservan su significado. El objetivo de `MTX06` es una proporción, por ejemplo 0,80 para 80 %. Quitar una meta la desactiva de forma lógica.
- La asignación individual o masiva copia la matriz del período para cada funcionario activo del cargo en la delegación. Repetirla conserva los valores ya asignados. Los funcionarios sin asignación explícita heredan la matriz del cargo. La escritura exige `goals.edit` y se limita a las delegaciones autorizadas. En los perfiles base, la asignación corresponde al administrador.
- El motor descuenta los días hábiles de ausencia, reúne actividades elegibles y atenciones aprobadas, y aplica un máximo de siete registros contados por funcionario al día. Varias evidencias aprobadas de una actividad cuentan una vez. El tope municipal de 120 % se aplica por ítem y también al cumplimiento final con bonificaciones y descuentos. Para visualizar el avance actual se consideran las actividades y los comentarios hasta la fecha de corte.
- El cierre conserva los valores, el avance, la delegación y los ítems evaluados en la fecha de corte. Una reapertura autorizada permite volver a calcular y el siguiente cierre guarda el resultado actualizado. Para períodos cerrados antes de estas migraciones, el sistema calcula con los datos disponibles porque falta una captura del cierre original.
- Inicio muestra estado y resultados globales al administrador, compara delegaciones autorizadas al coordinador, lista los resultados del equipo al delegado y presenta las metas y compromisos personales al funcionario. El selector de período reutiliza la selección compartida del portal.

## Archivos y migraciones

| Área | Archivos |
| --- | --- |
| Modelos y servicios | `operaciones/models.py`, `operaciones/metas.py`, `operaciones/calculos.py`, `operaciones/periodos.py`, `operaciones/resultados_metas.py` |
| CRUD, asignaciones y alcance | `portal/goal_assignments.py`, `portal/goals_views.py`, `portal/institutional_goals.py`, `portal/crud/positions.py`, `portal/crud/periods.py`, `portal/urls.py`, `sgr_core/admin.py` |
| Dashboard, cumplimiento y reportes | `portal/dashboard.py`, `portal/home_views.py`, `portal/compliance_views.py`, `portal/reports_views.py`, `portal/period_context.py`, `portal/context_processors.py` |
| Interfaz | `portal/templates/portal/{base,dashboard_goals,goal_assignment,goals,home,institutional_goal,position_goals}.html`, `portal/static/portal/css/sgr.css`, `portal/static/portal/js/sgr.js` |
| Pruebas | `portal/tests/test_metas_dashboard.py` |

- [0022_asignaciones_metas](../operaciones/migrations/0022_asignaciones_metas.py) crea la asignación con unicidad por período, funcionario e ítem.
- [0023_resultados_metas_cerrados](../operaciones/migrations/0023_resultados_metas_cerrados.py) crea el cierre de resultados y una captura por funcionario. Ambas migraciones son de esquema.
- El árbol de trabajo original contiene otras migraciones locales de `operaciones` que también parten de la base previa. Al combinar las ramas, la revisión deberá reconciliar el grafo de migraciones.

## Evidencia de ejecución

Entorno de prueba del 8 de diciembre de 2026 con Python 3.14.7, Django 5.2.17, SQLite y Channels en memoria.

| Verificación | Resultado observado |
| --- | --- |
| Suite inicial en `cfdae0a` | 613 pruebas aprobadas en 41,003 s. |
| Pruebas nuevas focalizadas | 10 pruebas aprobadas. Cubren CRUD, cierre, roles, asignaciones, actividad, cortes, ausencias y tablero. |
| Regresión completa | 623 pruebas aprobadas en 61,197 s. |
| Migración en SQLite nueva | Aplicadas `0022_asignaciones_metas` y `0023_resultados_metas_cerrados`. |
| `makemigrations --check --dry-run` | Sin cambios de esquema pendientes. |
| `manage.py check` y `node --check portal/static/portal/js/sgr.js` | Sin errores. |

Con `seed_demo` y el trimestre Oct-Dic 2026, el cliente de Django obtuvo estos resultados usando la base local cargada.

| Perfil | Inicio | Asignar metas | Funcionarios con metas en su tablero |
| --- | ---: | ---: | ---: |
| Administrador | 200 | 200 | 57 |
| Coordinador | 200 | 403 | 33 |
| Delegado | 200 | 403 | 13 |
| Funcionario | 200 | 403 | 1 |

La validación de interfaz inicial usó el cliente de Django y comprobación de sintaxis JavaScript. La [validación posterior en Microsoft Edge](validacion-visual-metas-dashboard.md) reúne las capturas y los casos confirmados en el navegador. Queda pendiente la validación sobre MariaDB.

## Reproducción local

Desde el árbol de trabajo `data/feature-metas-dashboard`, usar la base SQLite aislada de demostración.

```powershell
$env:DB_ENGINE = 'django.db.backends.sqlite3'
$env:REDIS_URL = 'memory'
../../.venv/Scripts/python.exe manage.py migrate --noinput
../../.venv/Scripts/python.exe manage.py seed_demo
../../.venv/Scripts/python.exe manage.py makemigrations --check --dry-run
../../.venv/Scripts/python.exe manage.py test --noinput
../../.venv/Scripts/python.exe manage.py runserver
```

1. Seleccionar **Trimestre Oct-Dic 2026** en Inicio. Comparar los cuatro perfiles con las cuentas de demostración que muestra `seed_demo`.
2. Como administrador, abrir **Metas y resultados** y luego **Metas institucionales**. Crear una meta con un indicador positivo, editarla y desactivarla.
3. En **Asignar metas**, elegir período, delegación y un cargo con matriz. Asignar un funcionario, repetir el envío y comprobar que la segunda operación indica que ya estaba asignado. Probar luego la asignación masiva del mismo cargo y la misma delegación.
4. En **Cumplimiento**, verificar que se muestre el objetivo ajustado junto al avance esperado. Cerrar un período de prueba y volver a seleccionarlo para consultar el resultado capturado.
