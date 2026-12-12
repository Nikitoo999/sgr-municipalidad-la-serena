# Inventario Django · diff contra 9522aab

Comparación de cuerpos AST de métodos test_* en las tres aplicaciones, usando git show de la línea base y los archivos actuales. El inventario de pruebas incluye los cambios locales sin commit. La fixture PDF sintética es un dato de prueba.

- Preexistentes sin cambios: **626**.
- Modificadas: **8**.
- Nuevas: **5**.
- Eliminadas: **0**.

| Archivo | Método | Cambio |
| --- | --- | --- |
| `portal/tests/test_agenda.py` | `AgendaTests.test_pdf_con_extension_jpg_no_persiste` | Nueva |
| `portal/tests/test_auth.py` | `PasswordResetCodeValidityTests.test_limites_de_vigencia_uso_e_intentos` | Nueva |
| `portal/tests/test_auth.py` | `LoginTests.test_login_bloqueo_por_intentos` | Modificada |
| `portal/tests/test_crud_attentions.py` | `AttentionsTestCase.test_csrf_rechaza_alta_sin_token_y_con_token_persiste` | Nueva |
| `portal/tests/test_crud_attentions.py` | `AttentionsTestCase.test_busqueda_literal_conserva_alcance_y_registros` | Nueva |
| `portal/tests/test_cumplimiento.py` | `FormulasTests.test_tope_de_120_por_ciento` | Modificada |
| `portal/tests/test_cumplimiento.py` | `CumplimientoTests.test_maximo_siete_actividades_por_dia` | Modificada |
| `portal/tests/test_metas_dashboard.py` | `MetasDashboardTests.test_meta_con_tareas_y_meta_cerrada_conservan_sus_datos` | Modificada |
| `portal/tests/test_metas_dashboard.py` | `MetasDashboardTests.test_ausencias_solapadas_y_limites_del_semaforo` | Modificada |
| `portal/tests/test_metas_dashboard.py` | `MetasDashboardTests.test_cierre_conserva_resultado_nombre_y_alcance_historico` | Modificada |
| `portal/tests/test_permission_matrix.py` | `PermissionMatrixParametrizedTests.test_matriz_permisos` | Modificada |
| `portal/tests/test_realtime.py` | `AttentionEventEmissionTests.test_sin_redis_la_atencion_igual_se_guarda` | Modificada |
| `portal/tests/test_realtime.py` | `AttentionEventEmissionTests.test_atenciones_siguen_disponibles_despues_de_un_404` | Nueva |

## Correspondencia con casos focales y de seguridad

| Caso | Técnica | Métodos y estado frente a la línea base |
| --- | --- | --- |
| CB-01 | Unidad con modelos | `test_permission_matrix.PermissionMatrixParametrizedTests.test_matriz_permisos` (Modificada) |
| CB-02 | Integración Django | `test_cumplimiento.CumplimientoTests.test_maximo_siete_actividades_por_dia` (Modificada) |
| CB-03 | Mixta: unidad e integración | `test_cumplimiento.FormulasTests.test_tope_de_120_por_ciento` (Modificada) · `test_metas_dashboard.MetasDashboardTests.test_tope_global_aun_con_bonificaciones` (Preexistente) |
| CB-04 | Integración Django | `test_metas_dashboard.MetasDashboardTests.test_ausencias_solapadas_y_limites_del_semaforo` (Modificada) |
| CB-05 | Integración Django | `test_metas_dashboard.MetasDashboardTests.test_asignacion_individual_masiva_idempotente_y_precedencia` (Preexistente) |
| CB-06 | Integración Django | `test_metas_dashboard.MetasDashboardTests.test_meta_con_tareas_y_meta_cerrada_conservan_sus_datos` (Modificada) |
| CB-07 | Integración Django | `test_metas_dashboard.MetasDashboardTests.test_cierre_conserva_resultado_nombre_y_alcance_historico` (Modificada) |
| CB-08 | Mixta: unidad e integración | `test_auth.PasswordResetCodeValidityTests.test_limites_de_vigencia_uso_e_intentos` (Nueva) · `test_auth.PasswordRecoveryTests.test_recovery_codigo_vencido` (Preexistente) · `test_auth.PasswordRecoveryTests.test_recovery_codigo_usado_no_reutilizable` (Preexistente) |
| CB-09 | Integración Django | `test_crud_attentions.AttentionsTestCase.test_csrf_rechaza_alta_sin_token_y_con_token_persiste` (Nueva) |
| CB-10 | Integración Django | `test_realtime.AttentionEventEmissionTests.test_sin_redis_la_atencion_igual_se_guarda` (Modificada) · `test_realtime.AttentionEventEmissionTests.test_attention_create_emits_event` (Preexistente) |
| SEG-01 | Integración Django | `test_crud_attentions.AttentionsTestCase.test_busqueda_literal_conserva_alcance_y_registros` (Nueva) |
| SEG-03 | Integración Django | `test_auth.LoginTests.test_login_bloqueo_por_intentos` (Modificada) · `test_auth.LoginTests.test_login_bloqueo_con_clave_correcta_rechazado` (Preexistente) |
| SEG-04 | Integración Django | `test_agenda.AgendaTests.test_pdf_con_extension_jpg_no_persiste` (Nueva) |
| SEG-05 | Integración Django | `test_realtime.AttentionEventEmissionTests.test_atenciones_siguen_disponibles_despues_de_un_404` (Nueva) · `test_realtime.AttentionEventEmissionTests.test_sin_redis_la_atencion_igual_se_guarda` (Modificada) |

SEG-02 y CN-01 a CN-10 son pruebas de navegador. MD-01 a MD-04 son pruebas de regresión visual o funcional de navegador.
