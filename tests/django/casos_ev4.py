"""Métodos de prueba y funciones medidas por caso de caja blanca."""

MATRIX = {
    "CB-01": (
        ["test_permission_matrix.PermissionMatrixParametrizedTests.test_matriz_permisos"],
        {"portal/access.py": ("has_permission",)},
    ),
    "CB-02": (
        ["test_cumplimiento.CumplimientoTests.test_maximo_siete_actividades_por_dia"],
        {"operaciones/calculos.py": ("registros_contados",)},
    ),
    "CB-03": (
        ["test_cumplimiento.FormulasTests.test_tope_de_120_por_ciento",
         "test_metas_dashboard.MetasDashboardTests.test_tope_global_aun_con_bonificaciones"],
        {"operaciones/calculos.py": ("puntaje_item", "calcular_cumplimiento")},
    ),
    "CB-04": (
        ["test_metas_dashboard.MetasDashboardTests.test_ausencias_solapadas_y_limites_del_semaforo"],
        {"operaciones/calculos.py": ("dias_libres", "factor_ajuste", "meta_ajustada")},
    ),
    "CB-05": (
        ["test_metas_dashboard.MetasDashboardTests.test_asignacion_individual_masiva_idempotente_y_precedencia"],
        {"operaciones/metas.py": ("asignar_matriz",)},
    ),
    "CB-06": (
        ["test_metas_dashboard.MetasDashboardTests.test_meta_con_tareas_y_meta_cerrada_conservan_sus_datos"],
        {"portal/institutional_goals.py": ("InstitutionalGoalView.get", "InstitutionalGoalView.post")},
    ),
    "CB-07": (
        ["test_metas_dashboard.MetasDashboardTests.test_cierre_conserva_resultado_nombre_y_alcance_historico"],
        {
            "operaciones/periodos.py": ("cerrar_trimestre",),
            "operaciones/resultados_metas.py": ("capturar_resultados",),
            "operaciones/calculos.py": ("calcular_cumplimiento",),
        },
    ),
    "CB-08": (
        ["test_auth.PasswordResetCodeValidityTests.test_limites_de_vigencia_uso_e_intentos",
         "test_auth.PasswordRecoveryTests.test_recovery_codigo_vencido",
         "test_auth.PasswordRecoveryTests.test_recovery_codigo_usado_no_reutilizable"],
        {"portal/models.py": ("PasswordResetCode.is_valid", "PasswordResetCode.is_expired", "PasswordResetCode.is_used")},
    ),
    "CB-09": (
        ["test_crud_attentions.AttentionsTestCase.test_csrf_rechaza_alta_sin_token_y_con_token_persiste"],
        {
            "django/middleware/csrf.py": ("CsrfViewMiddleware.process_view", "CsrfViewMiddleware._check_token"),
            "portal/crud/attentions.py": ("AttentionCreateView.form_valid",),
        },
    ),
    "CB-10": (
        ["test_realtime.AttentionEventEmissionTests.test_sin_redis_la_atencion_igual_se_guarda",
         "test_realtime.AttentionEventEmissionTests.test_attention_create_emits_event"],
        {"portal/crud/attentions.py": ("AttentionCreateView.form_valid", "_send_attention_event", "_broadcast_attention")},
    ),
}

SECURITY_MATRIX = {
    "SEG-01": (
        ["test_crud_attentions.AttentionsTestCase.test_busqueda_literal_conserva_alcance_y_registros"],
        {"portal/crud/search.py": ("apply_search",), "portal/crud/attentions.py": ("attentions_listing_queryset",)},
    ),
    "SEG-03": (
        ["test_auth.LoginTests.test_login_bloqueo_por_intentos",
         "test_auth.LoginTests.test_login_bloqueo_con_clave_correcta_rechazado"],
        {"portal/views.py": ("PortalLoginView.form_invalid", "PortalLoginView._is_locked_out")},
    ),
    "SEG-04": (
        ["test_agenda.AgendaTests.test_pdf_con_extension_jpg_no_persiste"],
        {"portal/agenda_views.py": ("EvidenceCreateView.post",)},
    ),
    "SEG-05": (
        ["test_realtime.AttentionEventEmissionTests.test_atenciones_siguen_disponibles_despues_de_un_404",
         "test_realtime.AttentionEventEmissionTests.test_sin_redis_la_atencion_igual_se_guarda"],
        {"portal/crud/attentions.py": ("_broadcast_attention", "AttentionDetailView.get")},
    ),
}
