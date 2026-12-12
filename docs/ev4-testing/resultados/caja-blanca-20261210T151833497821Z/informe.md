# Resultados Django EV4

- Alcance: caja blanca focal EV4.
- Inicio UTC: `2026-12-10T15:18:33.499820+00:00`.
- Commit del SGR: `9522aab928e3f68cb24c686d4cd7680dab7a353e`.
- Duración con preparación y cierre de Django: **7.267 s**.
- Django: 14 ejecutadas, 14 aprobadas, 0 fallos, 0 errores y 0 omitidas.
- [Sesión de Django](django.log) · [Resultado estructurado](informe.json).

## CB-01 · Aprobado

- `portal.tests.test_permission_matrix.PermissionMatrixParametrizedTests.test_matriz_permisos` · Aprobado · 0.1386 s

| Función medida | Líneas | Ramas |
| --- | ---: | ---: |
| `portal/access.py::has_permission` | 5/6 | 3/4 |

## CB-02 · Aprobado

- `portal.tests.test_cumplimiento.CumplimientoTests.test_maximo_siete_actividades_por_dia` · Aprobado · 0.0449 s

| Función medida | Líneas | Ramas |
| --- | ---: | ---: |
| `operaciones/calculos.py::registros_contados` | 9/10 | 5/6 |

## CB-03 · Aprobado

- `portal.tests.test_cumplimiento.FormulasTests.test_tope_de_120_por_ciento` · Aprobado · 0.0003 s
- `portal.tests.test_metas_dashboard.MetasDashboardTests.test_tope_global_aun_con_bonificaciones` · Aprobado · 0.0299 s

| Función medida | Líneas | Ramas |
| --- | ---: | ---: |
| `operaciones/calculos.py::puntaje_item` | 2/2 | Sin ramas |
| `operaciones/calculos.py::calcular_cumplimiento` | 32/42 | 6/14 |

## CB-04 · Aprobado

- `portal.tests.test_metas_dashboard.MetasDashboardTests.test_ausencias_solapadas_y_limites_del_semaforo` · Aprobado · 0.0276 s

| Función medida | Líneas | Ramas |
| --- | ---: | ---: |
| `operaciones/calculos.py::dias_libres` | 9/10 | 3/4 |
| `operaciones/calculos.py::factor_ajuste` | 4/5 | 1/2 |
| `operaciones/calculos.py::meta_ajustada` | 1/1 | Sin ramas |

## CB-05 · Aprobado

- `portal.tests.test_metas_dashboard.MetasDashboardTests.test_asignacion_individual_masiva_idempotente_y_precedencia` · Aprobado · 0.3084 s

| Función medida | Líneas | Ramas |
| --- | ---: | ---: |
| `operaciones/metas.py::asignar_matriz` | 13/16 | 5/8 |

## CB-06 · Aprobado

- `portal.tests.test_metas_dashboard.MetasDashboardTests.test_meta_con_tareas_y_meta_cerrada_conservan_sus_datos` · Aprobado · 0.1724 s

| Función medida | Líneas | Ramas |
| --- | ---: | ---: |
| `portal/institutional_goals.py::InstitutionalGoalView.get` | 4/7 | 2/4 |
| `portal/institutional_goals.py::InstitutionalGoalView.post` | 21/31 | 9/18 |

## CB-07 · Aprobado

- `portal.tests.test_metas_dashboard.MetasDashboardTests.test_cierre_conserva_resultado_nombre_y_alcance_historico` · Aprobado · 0.1247 s

| Función medida | Líneas | Ramas |
| --- | ---: | ---: |
| `operaciones/periodos.py::cerrar_trimestre` | 42/55 | 14/22 |
| `operaciones/resultados_metas.py::capturar_resultados` | 14/14 | 3/4 |
| `operaciones/calculos.py::calcular_cumplimiento` | 35/42 | 9/14 |

## CB-08 · Aprobado

- `portal.tests.test_auth.PasswordResetCodeValidityTests.test_limites_de_vigencia_uso_e_intentos` · Aprobado · 0.0022 s
- `portal.tests.test_auth.PasswordRecoveryTests.test_recovery_codigo_vencido` · Aprobado · 0.0108 s
- `portal.tests.test_auth.PasswordRecoveryTests.test_recovery_codigo_usado_no_reutilizable` · Aprobado · 0.0074 s

| Función medida | Líneas | Ramas |
| --- | ---: | ---: |
| `portal/models.py::PasswordResetCode.is_valid` | 3/3 | 2/2 |
| `portal/models.py::PasswordResetCode.is_expired` | 2/2 | Sin ramas |
| `portal/models.py::PasswordResetCode.is_used` | 1/1 | Sin ramas |

## CB-09 · Aprobado

- `portal.tests.test_crud_attentions.AttentionsTestCase.test_csrf_rechaza_alta_sin_token_y_con_token_persiste` · Aprobado · 0.1024 s

| Función medida | Líneas | Ramas |
| --- | ---: | ---: |
| `django/middleware/csrf.py::CsrfViewMiddleware.process_view` | 12/21 | 7/14 |
| `django/middleware/csrf.py::CsrfViewMiddleware._check_token` | 16/27 | 5/8 |
| `portal/crud/attentions.py::AttentionCreateView.form_valid` | 15/17 | 2/4 |

## CB-10 · Aprobado

- `portal.tests.test_realtime.AttentionEventEmissionTests.test_sin_redis_la_atencion_igual_se_guarda` · Aprobado · 0.0448 s
- `portal.tests.test_realtime.AttentionEventEmissionTests.test_attention_create_emits_event` · Aprobado · 0.0405 s

| Función medida | Líneas | Ramas |
| --- | ---: | ---: |
| `portal/crud/attentions.py::AttentionCreateView.form_valid` | 15/17 | 2/4 |
| `portal/crud/attentions.py::_send_attention_event` | 5/6 | 1/2 |
| `portal/crud/attentions.py::_broadcast_attention` | 4/4 | Sin ramas |

## Cobertura de funciones seleccionadas del SGR

- Funciones únicas: 18.
- Líneas: 190/232 (81.9 %).
- Ramas: 60/94 (63.83 %).
- El middleware de Django se informa por separado dentro de CB-09.
