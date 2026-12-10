from django.urls import include, path
from django.views.generic import RedirectView
from .goals_views import GoalsView
from .goal_assignments import GoalAssignmentView
from .institutional_goals import InstitutionalGoalView
from .period_context import SwitchPeriodView
from .agenda_views import (
    ActivityCreateView,
    AgendaView,
    EvidenceCreateView,
    EvidenceValidateView,
    TaskReassignView,
    KanbanRedirectView,
    KanbanTaskStatusChangeRedirectView,
    OrganigramView,
    PendingTransferExecuteView,
    PendingTransferView,
    TaskStatusChangeView,
)
from .compliance_views import ComplianceView, DayOffCreateView, FeedbackCreateView
from .audit_views import AuditLogView
from .notices_views import AlertReviewView, NoticesMarkReadView, NoticesView
from .tubes_views import (
    TubeCloseView, TubeCommentView, TubeCreateView, TubeDetailView, TubeEditView,
    TubeEvidenceCreateView, TubeEvidenceDeleteView, TubeEvidenceReviewView, TubeListView,
    TubeReassignView, TubeReopenView, TubeRescheduleView, TubeStatusView, TubeUpdateView,
)
from .reports_views import ReportsChartsView, ReportsView

from .crud import registered_modules
from .home_views import HomeView, ModulePlaceholderView, SwitchDelegationView
from .modules import MODULE_ORDER
from .views import (
    PortalLoginView,
    PortalLogoutView,
    FirstLoginPasswordChangeView,
    ProfileView,
    PasswordResetRequestView,
    PasswordResetVerifyView,
    PasswordResetResendView,
    PasswordResetConfirmView,
)


def _placeholder_kwargs(module):
    return {"module": module}


_placeholder_paths = {
    "goals": "metas-institucionales/",
    "tasks": "agenda-tareas/",
    "achievements": "cumplimiento/",
    "reports": "reportes/",
}

#: Módulos que ya tienen CRUD real (Parte 4+): los gestiona portal.crud.urls.
_crud_modules = {module.module_key for module in registered_modules()}
#: Módulos con vista propia (ni CRUD ni placeholder).
_custom_modules = {"goals", "tasks", "achievements", "reports"}

# Los módulos que NO tienen CRUD ni vista propia pueden tener una vista
# placeholder (ver lazo al final de este archivo).
# Nota: los módulos de _placeholder_paths también están en _custom_modules,
# por lo que el lazo siguiente no genera rutas adicionales. Si en el futuro se
# añade un módulo sin CRUD ni vista propia, y se desea un placeholder,
# añádale su clave a _placeholder_paths (o a _custom_modules para eliminarlo).
_placeholder_keys = set(_placeholder_paths.keys())

urlpatterns = [
    path('', PortalLoginView.as_view(), name='login'),
    path('login/', PortalLoginView.as_view(), name='login'),
    path('logout/', PortalLogoutView.as_view(), name='logout'),
    path('inicio/', HomeView.as_view(), name='home'),
    path('delegacion-activa/', SwitchDelegationView.as_view(), name='switch_delegation'),
    path('periodo-activo/', SwitchPeriodView.as_view(), name='switch_period'),
    path('dashboard/', RedirectView.as_view(pattern_name='home', permanent=False), name='dashboard'),
    path('perfil/', ProfileView.as_view(), name='profile'),
    path('cambiar-clave-inicial/', FirstLoginPasswordChangeView.as_view(), name='first_login_password_change'),
    path('recuperar/', PasswordResetRequestView.as_view(), name='password_reset_request'),
    path('recuperar/verificar/', PasswordResetVerifyView.as_view(), name='password_reset_verify'),
    path('recuperar/reenviar/', PasswordResetResendView.as_view(), name='password_reset_resend'),
    path('recuperar/nueva-clave/', PasswordResetConfirmView.as_view(), name='password_reset_confirm'),
    path('metas-institucionales/', GoalsView.as_view(), name='goals'),
    path('metas-institucionales/asignar/', GoalAssignmentView.as_view(), name='goal_assignment'),
    path('metas-institucionales/nueva/', InstitutionalGoalView.as_view(action="create", operation="create"), name='institutional_goal_create'),
    path('metas-institucionales/<int:pk>/', InstitutionalGoalView.as_view(), name='institutional_goal_detail'),
    path('metas-institucionales/<int:pk>/editar/', InstitutionalGoalView.as_view(action="edit", operation="edit"), name='institutional_goal_edit'),
    path('metas-institucionales/<int:pk>/desactivar/', InstitutionalGoalView.as_view(action="delete", operation="disable"), name='institutional_goal_disable'),
    path('agenda-tareas/', AgendaView.as_view(), name='tasks'),
    path('agenda-tareas/actividades/<int:activity_id>/evidencia/', EvidenceCreateView.as_view(), name='evidence_create'),
    path('agenda-tareas/evidencias/<int:evidence_id>/validar/', EvidenceValidateView.as_view(), name='evidence_validate'),
    path('agenda-tareas/<int:task_id>/reasignar/', TaskReassignView.as_view(), name='task_reassign'),
    path('agenda-tareas/<int:task_id>/actividades/nueva/', ActivityCreateView.as_view(), name='activity_create'),
    path('kanban-tareas/', KanbanRedirectView.as_view(), name='kanban_tasks'),
    path(
        'kanban-tareas/<int:task_id>/cambiar-estado/',
        KanbanTaskStatusChangeRedirectView.as_view(),
        name='kanban_task_status_change',
    ),
    path('organigrama/', OrganigramView.as_view(), name='organigrama'),
    path('pendientes-traspaso/', PendingTransferView.as_view(), name='pending_transfer'),
    path(
        'pendientes-traspaso/<int:task_id>/traspasar/',
        PendingTransferExecuteView.as_view(),
        name='pending_transfer_execute',
    ),
    path('cumplimiento/', ComplianceView.as_view(), name='achievements'),
    path('cumplimiento/<int:employee_id>/comentarios/nuevo/', FeedbackCreateView.as_view(), name='feedback_create'),
    path('cumplimiento/<int:employee_id>/dias-libres/nuevo/', DayOffCreateView.as_view(), name='day_off_create'),
    path('cumplimiento/tubos/', TubeListView.as_view(), name='tubes'),
    path('avisos/', NoticesView.as_view(), name='notices'),
    path('auditoria/', AuditLogView.as_view(), name='audit_log'),
    path('avisos/marcar-leidos/', NoticesMarkReadView.as_view(), name='notices_mark_read'),
    path('avisos/alerta-revisada/', AlertReviewView.as_view(), name='alert_review'),
    path('cumplimiento/tubos/nuevo/', TubeCreateView.as_view(), name='tube_create'),
    path('cumplimiento/tubos/<int:entry_id>/estado/', TubeStatusView.as_view(), name='tube_status'),
    path('cumplimiento/tubos/<int:entry_id>/cerrar/', TubeCloseView.as_view(), name='tube_close'),
    path('cumplimiento/tubos/<int:entry_id>/', TubeDetailView.as_view(), name='tube_detail'),
    path('cumplimiento/tubos/<int:entry_id>/reprogramar/', TubeRescheduleView.as_view(), name='tube_reschedule'),
    path('cumplimiento/tubos/<int:entry_id>/reasignar/', TubeReassignView.as_view(), name='tube_reassign'),
    path('cumplimiento/tubos/<int:entry_id>/comentarios/nuevo/', TubeCommentView.as_view(), name='tube_comment'),
    # Tubo de compromisos: reapertura, edición de datos y evidencias con validación.
    path('cumplimiento/tubos/<int:entry_id>/reabrir/', TubeReopenView.as_view(), name='tube_reopen'),
    path('cumplimiento/tubos/<int:entry_id>/editar/', TubeEditView.as_view(), name='tube_edit'),
    path('cumplimiento/tubos/<int:entry_id>/actualizar/', TubeUpdateView.as_view(), name='tube_update'),
    path('cumplimiento/tubos/<int:entry_id>/evidencias/nueva/', TubeEvidenceCreateView.as_view(),
         name='tube_evidence_create'),
    path('cumplimiento/tubos/evidencias/<int:evidence_id>/validar/', TubeEvidenceReviewView.as_view(),
         name='tube_evidence_review'),
    path('cumplimiento/tubos/evidencias/<int:evidence_id>/quitar/', TubeEvidenceDeleteView.as_view(),
         name='tube_evidence_delete'),
    path('', include('portal.crud.urls')),
    path('reportes/', ReportsView.as_view(), name='reports'),
    path('reportes/graficos/', ReportsChartsView.as_view(), name='reports_charts'),
]

# Generar placeholders para módulos que no tienen CRUD ni vistas propias.
# Los módulos con CRUD o con vista propia se omiten aquí.
for _module in MODULE_ORDER:
    if _module in _custom_modules:
        # Ya tiene vista propia: no se genera placeholder
        continue
    if _module in _crud_modules:
        # Ya tiene CRUD: no se genera placeholder (se incluye por portal.crud.urls)
        continue
    if _module not in _placeholder_paths:
        # No tiene path declarado: no se genera placeholder
        continue
    urlpatterns.append(
        path(
            _placeholder_paths[_module],
            ModulePlaceholderView.as_view(module=_module),
            name=_module,
        )
    )
