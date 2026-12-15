# Cierre funcional de KPI

Base: `release/sgr-final` desde `45c9966`. Esta fase conserva las ponderaciones
actuales; no integra los indicadores institucionales con el puntaje de matriz
porque en los requisitos disponibles no hay una fórmula aprobada para hacerlo.

## Motores y fuente de resultados

El proyecto contiene dos representaciones que no deben confundirse:

- La matriz operativa por cargo y período usa `PositionItemGoal` y
  `calcular_cumplimiento`. Recibe actividades de tareas con evidencia validada,
  atenciones aprobadas y, para `MTX06`, solicitudes del tubo. Esta corresponde
  a los requerimientos de matriz descritos en `decisiones_unidad3.md` y
  `validacion-metas-dashboard.md`.
- El plan institucional usa `InstitutionalGoal`, `MeasurementItem` y
  `Achievement`. Los indicadores conservan línea base y objetivo, pero no hay
  una fórmula que los conecte con las actividades, tubos o evidencias. El
  porcentaje `Achievement` es independiente y el seed de demostración le
  asigna 45 %. No se usará como sustituto del resultado de matriz ni se
  sincronizará automáticamente sin una regla aprobada.

Por tanto, el resultado operativo de KPI que alimenta Cumplimiento, Inicio y
Reportes sigue siendo el motor de matriz. La medición automática de los
indicadores institucionales queda pendiente de una definición funcional que
aclare denominadores, periodos, responsable de aprobación y vínculo con metas.

## Cambios implementados

- **Ranking:** Reports ahora incorpora únicamente funcionarios cuyo cargo
  tiene `is_evaluated=True`; ya no infiere la exclusión solo del código `CAR01`.
- **Seed de ítems:** los nuevos ítems internos nacen con `requires_contact=False`.
  Para códigos existentes se actualizan nombre y estado como antes, pero se
  preserva el requisito de contacto ya configurado por la Municipalidad. Esto
  evita cambiar una decisión local al reejecutar el seed.
- **Tarjeta de pendientes:** el cálculo existente suma atenciones abiertas y
  tubos activos. Se conservó ese cálculo y la tarjeta ahora lo denomina
  “Atenciones y tubos abiertos”, en lugar de atribuir todo el total a
  compromisos. No se incluyeron tareas adicionales porque no hay una regla
  disponible que defina su agregación con tubos y evite doble conteo.
- **Cobertura parametrizada:** `portal/tests/test_kpi_matrix.py` carga la matriz
  seed para los cinco cargos y verifica las 22 claves y las 30 asignaciones
  cargo/ítem. Comprueba metas y pesos, evidencia duplicada, evidencia sin
  aprobación, requisitos de contacto, fechas fuera del período y el cálculo de
  `MTX06` con estados “realizado”, “pendiente”, sin teléfono y “no aplica”.
  Mantiene explícitamente CAR06 en 85 %; no agrega ni redistribuye el 15 %.
- **Regresión del seed:** `operaciones/tests/test_seed_metas_cargos.py` verifica
  que las nuevas entradas internas se creen sin requisito de contacto y que
  una configuración de contacto ya existente sobreviva a ejecuciones
  repetidas.
- **Ranking y contador:** `test_reportes.py` cubre un cargo no evaluable cuyo
  código no es `CAR01`; `test_global_period.py` confirma que el contador y su
  etiqueta corresponden a atenciones más tubos dentro del período seleccionado.

## Resultados de validación

- Pruebas focalizadas de KPI, seed, ranking, período y dashboard: **46
  aprobadas**.
- Suite completa Django: **675 aprobadas**, respecto de la línea base de 672.
- `manage.py check`: aprobado.
- `makemigrations --check --dry-run`: sin cambios de esquema.
- `node --check portal/static/portal/js/sgr.js`: aprobado.
- `git diff --check`: aprobado.
- Los tests de integración usaron SQLite y `REDIS_URL=memory`; no prueban
  compatibilidad MariaDB ni Redis real.

## Limitaciones y asuntos pendientes

- No está disponible el Excel original municipal. Las metas y ponderaciones
  probadas son las constantes de `seed_metas_cargos.py`, no una certificación
  contra el documento aprobado.
- CAR06 continúa sumando 85 %. El motor normaliza el porcentaje respecto de la
  suma de pesos configurada; no se inventó ni distribuyó el porcentaje faltante.
- La configuración existente `requires_contact` se preserva incluso para un
  código interno; resolver cualquier valor preexistente que difiera del seed
  requiere revisión municipal, no una sobreescritura automática.
- La prueba de los 22 códigos verifica la matriz seed y el motor de actividades;
  la trayectoria genérica de atenciones aprobadas se cubre en
  `test_flujo_matriz.py`. No hay una fórmula aprobada para convertir
  `MeasurementItem` en avance automático ni una validación con datos reales.
- Los indicadores institucionales siguen siendo independientes y no deben
  presentarse como cálculo automático derivado de evidencias.
- La validación no incluyó MariaDB, Redis, datos productivos ni despliegue.
