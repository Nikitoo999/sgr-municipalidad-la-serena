# EV4 · Caja blanca con Django

## Alcance y reproducción

Los diez casos de la [línea base del plan](plan-de-pruebas-inicial.md) se mapean a catorce métodos de pruebas Django. Se reutilizaron métodos existentes y se añadieron límites o controles que faltaban. Dos métodos son nuevos: la unidad de vigencia del código de recuperación y la integración CSRF. El runner arranca una SQLite de pruebas en memoria con datos ficticios, almacenamiento temporal por ejecución, correo en memoria y Channels en memoria. El fallo de Redis se produce mediante un objeto simulado. La regresión se inició en un proceso nuevo después de completar la ejecución focal.

Desde la raíz de `feature/ev4-testing`:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-testing.txt
.\.venv\Scripts\python.exe -B tests/django/run_white_box.py
.\.venv\Scripts\python.exe -B tests/django/run_white_box.py --case CB-09
.\.venv\Scripts\python.exe -B tests/django/run_white_box.py --regresion
```

Se puede repetir `--case` para seleccionar varios IDs. El ejecutor indica el directorio de la ejecución y genera un informe Markdown, un JSON y un registro de Django. La opción `--regresion` escribe también el JSON global nativo de coverage.py. Las contraseñas de ejemplo y los tokens de prueba quedan fuera del informe.

## Resultados y trazabilidad interna

**Ejecución focal final:** 10/10 casos aprobados, 14/14 métodos aprobados, con cero fallos, errores u omisiones. Inicio el 10 de diciembre de 2026 a las 15:18:33 UTC. Duración con preparación y cierre **7,267 s**. [Informe focal](resultados/caja-blanca-20261210T151833497821Z/informe.md) · [JSON por función y caso](resultados/caja-blanca-20261210T151833497821Z/informe.json) · [Registro Django](resultados/caja-blanca-20261210T151833497821Z/django.log)

**Regresión completa posterior:** 636/636 pruebas aprobadas, con cero fallos, errores u omisiones. Inicio a las 15:18:54 UTC. Duración con preparación y cierre **80,462 s**. También se verificó la ejecución individual de CB-09. [Informe de regresión](resultados/regresion-django-20261210T151854756470Z/informe.md) · [JSON de regresión](resultados/regresion-django-20261210T151854756470Z/informe.json) · [CB-09 individual](resultados/caja-blanca-20261210T152029234276Z/informe.md)

| ID y tipo | Fragmento, condiciones y entradas | Resultado comprobado | Seguridad |
| --- | --- | --- | --- |
| **CB-01 · Unidad con modelos** | `has_permission()` comprueba `if role.is_virtual: return True` o consulta `RolePermission.objects.filter(...).exists()`. Se reutilizó la matriz de roles con el funcionario y el par `attentions.create`, el par no concedido `roles.view` y el superusuario ante `roles.view`. | `True`, `False` y `True`, respectivamente. La rama sin rol quedó fuera del contexto focal de este caso. | Confidencialidad e integridad. OWASP A01. [Código](../../portal/access.py#L123) |
| **CB-02 · Integración de cálculo y ORM** | `if por_dia[dia] < MAX_ACTIVIDADES_POR_DIA` en `registros_contados()`. Se prepararon seis, siete y ocho actividades elegibles de un día, con un ítem diferente en la octava, y una más al día siguiente. | Se cuentan 6, 7 y 7 en el primer día, y 8 en total tras sumar el segundo día. Las nueve actividades fuente permanecen en la base. | Integridad del indicador. [Código](../../operaciones/calculos.py#L202) |
| **CB-03 · Unidad de fórmula e integración de cálculo y ORM** | `min(razon, tope) * ponderador` para 1,19, 1,20 y 1,21, con peso 100. En `calcular_cumplimiento()`, el total se limita a `suma_pesos * TOPE_CUMPLIMIENTO`. Meta 10, 14 registros elegibles y 10 puntos de bonificación. | 119,00, 120,00 y 120,00 puntos. Ítem y total limitados a 120,00 con bonificación computada de 10. | Integridad del cálculo. [Fórmula](../../operaciones/calculos.py#L113) · [Cálculo](../../operaciones/calculos.py#L297) |
| **CB-04 · Integración de cálculo y ORM** | `libres \|= set(dias_habiles(desde, hasta))` deduplica la intersección. `factor_ajuste()` divide días efectivos por hábiles y `meta_ajustada()` aplica el factor. Semana de cinco hábiles, meta 10,00, control vacío y ausencias lunes–martes y martes–miércoles. | Factor 1 y meta 10,00 para el control. Tres días libres únicos, factor 0,40 y meta 4,00 con ausencias. | Integridad del indicador. [Código](../../operaciones/calculos.py#L53) |
| **CB-05 · Integración de vista, servicio y ORM** | `new_ids = [pk for pk in employee_ids if pk not in existing]`. A se asigna individualmente con 10,00. Después se cambia la matriz a 15,00 y se solicita dos veces una asignación masiva que incluye a A y B. | A conserva 10,00, B recibe 15,00 y la repetición deja dos filas. El intento posterior al cierre conserva esas dos asignaciones. | Integridad y unicidad. [Código](../../operaciones/metas.py#L51) |
| **CB-06 · Integración HTTP y persistencia** | El GET de edición muestra detalle si `goal.period.status == "Cerrado"`. El POST exige `status="En curso"` antes de guardar. Indicador inicial 10,00, control abierto 12,00 e intento cerrado 13,00 con un nombre distinto. | El control responde 302 y guarda 12,00. Tras cerrar, el GET muestra el detalle sin «Guardar meta», el POST devuelve 404 y se conservan el nombre de la meta y el objetivo 12,00. | Integridad del período cerrado. [Código](../../portal/institutional_goals.py#L102) |
| **CB-07 · Integración de cierre, cálculo y ORM** | `cerrar_trimestre()` llama a `capturar_resultados()` antes del traspaso. Se calcula con `corte = min(timezone.localdate(), period.end_date)` y se lee el resultado guardado cuando coincide la delegación. Meta 10, actividad del 5 de octubre, corte el 6 y segunda actividad el 8. Tras el cierre cambian el nombre del ítem, la delegación y la validación de evidencia. | Se conserva 10,00 %, el nombre histórico y el registro del día 5. La delegación posterior no obtiene ítems del histórico de origen. | Integridad y trazabilidad. [Cierre](../../operaciones/periodos.py#L106) · [Captura](../../operaciones/resultados_metas.py#L68) |
| **CB-08 · Unidad del modelo e integración HTTP complementaria** | `now > expires_at`, `is_used() or is_expired()` y `attempts < max_attempts`. Reloj a −1 μs, 0 y +1 μs de la expiración, además de código marcado usado y código a 5/5 intentos. | La unidad obtiene válido, válido, inválido, inválido e inválido. También pasan los flujos HTTP de código vencido y usado. | Confidencialidad y autenticación. OWASP A07. [Código](../../portal/models.py#L32) |
| **CB-09 · Integración HTTP, middleware y persistencia** | `CsrfViewMiddleware` está habilitado. Se usa `Client(enforce_csrf_checks=True)` con una sesión autorizada, dos descripciones ficticias y un token obtenido del propio formulario para el control. | Sin token, 403, mismo conjunto de identificadores y ausencia del registro rechazado. Con token, 302 y una única atención nueva perteneciente al funcionario del escenario. | Integridad y OWASP A01. [Configuración](../../config/settings.py#L42) · [Alta](../../portal/crud/attentions.py#L667) |
| **CB-10 · Integración HTTP, ORM y Channels simulado** | El alta programa la publicación con `transaction.on_commit()`. El caso ejecuta los callbacks y simula `ConnectionError` en `group_send()`. Se reutilizó además el control de envío normal a los grupos de la delegación y global. | 302, una sola atención con la descripción prevista y advertencia con su identificador. El control normal registra la emisión a ambos grupos. | Disponibilidad y trazabilidad. OWASP A10. [Publicador](../../portal/crud/attentions.py#L624) · [Programación](../../portal/crud/attentions.py#L667) |

Los casos de integridad de negocio se relacionan con esa propiedad directamente. A01, A07 y A10 se aplican a los controles de acceso y autenticación, y a la gestión de fallos, según el caso. [OWASP Top 10:2025](https://top10.owasp.org/)

## Lectura de la cobertura

Coverage.py **7.18.0** mide líneas ejecutables y transiciones entre líneas. El informe focal usa el contexto de cada ID y extrae las funciones del mapa de pruebas. El agregado deduplica las funciones invocadas por varios casos y reúne lo cubierto en sus contextos. Las condiciones verificadas con entradas límite siguen registradas aunque la fórmula use una expresión sin ramas reportadas por coverage.py. [Medición de ramas](https://coverage.readthedocs.io/en/latest/branch.html)

- **Selección focal del SGR:** 18 funciones únicas, **190/232 líneas (81,90 %)** y **60/94 ramas (63,83 %)**. Por ejemplo, `has_permission()` logró 5/6 líneas y 3/4 ramas, `registros_contados()` 9/10 y 5/6, y `PasswordResetCode.is_valid()` 3/3 y 2/2. El JSON registra las líneas y transiciones faltantes por caso.
- **Dependencia medida aparte en CB-09:** dos funciones de CSRF de Django. `process_view()` logró 12/21 líneas y 7/14 ramas. `_check_token()` logró 16/27 y 5/8. Estas cifras corresponden al control con y sin token, sin incorporar todos los escenarios del middleware al plan.
- **Cobertura global de regresión:** 78 archivos en `portal`, `operaciones`, `sgr_core` y `config`, con **7.255/8.159 líneas (88,92 %)** y **1.725/2.320 ramas (74,35 %)**. Se excluyen pruebas, migraciones y `config/settings_testing.py`. Las funciones externas de Django quedan fuera del denominador global. [Cobertura global por archivo](resultados/regresion-django-20261210T151854756470Z/cobertura-global.json)

## Cumplimiento del cronograma

Las jornadas del plan son relativas. El registro indica los hitos acreditados por fecha real, con la revisión de integrantes pendiente de asignación.

| Jornada | Fecha real y cumplimiento | Evidencia |
| --- | --- | --- |
| J1 · Plan | Plan conservado antes de la demostración del 10 de diciembre de 2026. La aprobación formal del equipo no figura en la evidencia. | [Línea base](plan-de-pruebas-inicial.md) |
| J2 · Entorno | 10 de diciembre de 2026. Aislamiento y conectividad verificados. | [Entorno Selenium](entorno-selenium.md) |
| J3 · Caja blanca | 10 de diciembre de 2026, ejecución final a las 15:18:33 UTC. 10/10 casos focales ejecutados y aprobados. Se ejecutó después de J4, según el orden de autorización de las fases. | [Resultado focal](resultados/caja-blanca-20261210T151833497821Z/informe.md) |
| J4 · Caja negra | 10 de diciembre de 2026, 15:01:43 UTC. 10/10 ejecutados y 9/10 aprobados en el plan inicial. | [Resultado Selenium](resultados/caja-negra-20261210T150143889117Z/informe.md) |
| J5 · Revisión | 10 de diciembre de 2026. Regresión completa aprobada, matriz ejecutada e investigación del PDF documentada. La confirmación posterior del formato resolvió EV4-CN-01 como error de diseño del caso. | [Regresión](resultados/regresion-django-20261210T151854756470Z/informe.md) · [Dictamen EV4-CN-01](hallazgo-ev4-cn-01.md) |

Al cierre de la fase de caja blanca, el balance del **plan inicial** era de 20/20 casos ejecutados y 19/20 aprobados. CN-08 conserva ese resultado histórico. La reejecución de la revisión 2 quedó registrada aparte. [Resultados de caja negra](caja-negra.md#revisión-2--cn-08)
