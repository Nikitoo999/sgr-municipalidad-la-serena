"""URLs de la API móvil (v1)."""

from django.urls import path

from . import auth, views

app_name = "api_movil"

urlpatterns = [
    # Autenticación
    path("auth/login/", auth.ApiLoginView.as_view(), name="api_login"),
    path("auth/logout/", auth.ApiLogoutView.as_view(), name="api_logout"),
    path("auth/user/", auth.ApiUserView.as_view(), name="api_user"),
    path("auth/cambiar-clave/", auth.ApiChangePasswordView.as_view(), name="api_change_password"),
    path("avisos/", views.MobileNoticesView.as_view(), name="api_notices"),
    path("agenda/", views.CompromisoListView.as_view(agenda=True), name="api_agenda"),
    path("agenda/tareas/<int:task_id>/", views.CompromisoDetailView.as_view(agenda=True), name="api_agenda_task"),
    path("agenda/tareas/<int:task_id>/actividades/", views.MobileActivityView.as_view(), name="api_activity_create"),
    path("agenda/tareas/<int:task_id>/evidencia/", views.CompromisoEvidenceView.as_view(agenda=True), name="api_agenda_task_upload"),
    path("agenda/tareas/<int:task_id>/evidencias/<int:evidence_id>/", views.EvidenceFileView.as_view(agenda=True), name="api_agenda_task_file"),
    path("agenda/<int:entry_id>/", views.CompromisoDetailView.as_view(agenda=True), name="api_agenda_detail"),
    path("agenda/<int:entry_id>/evidencia/", views.CompromisoEvidenceView.as_view(agenda=True), name="api_agenda_upload"),
    path("agenda/<int:entry_id>/evidencias/<int:evidence_id>/", views.EvidenceFileView.as_view(agenda=True), name="api_agenda_file"),
    # Compromisos (tubos)
    path("compromisos/", views.CompromisoListView.as_view(), name="api_compromisos_list"),
    path("compromisos/<int:entry_id>/", views.CompromisoDetailView.as_view(), name="api_compromiso_detail"),
    path("compromisos/<int:entry_id>/cerrar/", views.CompromisoCloseView.as_view(), name="api_compromiso_close"),
    path("compromisos/<int:entry_id>/evidencia/", views.CompromisoEvidenceView.as_view(), name="api_compromiso_evidence"),
    path("compromisos/<int:entry_id>/foto/", views.TubeProofImageView.as_view(), name="api_compromiso_photo"),
    path(
        "compromisos/<int:entry_id>/evidencias/<int:evidence_id>/",
        views.EvidenceFileView.as_view(),
        name="api_evidence_file",
    ),
]
