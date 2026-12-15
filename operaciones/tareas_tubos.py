"""Proyección de tareas de agenda al Tubo de Trabajo."""

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from .models import Activity, Attention, Evidence, ReviewStatus, Task, TubeEntry, TubeStatusChange
from portal.validators import validate_image_file


STATUS_MAP = {
    "Pendiente": TubeEntry.Status.PENDING,
    "En Progreso": TubeEntry.Status.IN_PROGRESS,
    # El cierre en tubos exige una foto y el código de verificación.
    "Completada": TubeEntry.Status.IN_PROGRESS,
}


class EvidenceSubmissionConflict(ValidationError):
    """La actividad no está disponible para recibir otra evidencia."""

    def __init__(self, message, *, code="evidencia_duplicada"):
        super().__init__(message)
        self.code = code


def guardar_tarea_en_tubo(task, user=None):
    """Guarda una tarea nueva y su solicitud como una sola operación."""
    with transaction.atomic():
        task.save()
        vincular_tubo(task, user=user)
    return task


@transaction.atomic
def vincular_tubo(task, user=None, *, buscar_migracion_anterior=False):
    """Crea una única solicitud o vincula la generada por el comando anterior."""
    Task.objects.select_for_update().get(pk=task.pk)
    existing = TubeEntry.objects.filter(source_task=task).first()
    if existing is not None:
        return existing, False
    if buscar_migracion_anterior:
        marker = f"Tarea migrada del Kanban (ID {task.pk})."
        existing = TubeEntry.objects.filter(
            source_task__isnull=True, notes__startswith=marker,
        ).order_by("pk").first()
        if existing is not None:
            existing.source_task = task
            existing.save(update_fields=["source_task"])
            return existing, False

    delegation = task.goal.delegation
    responsible = task.assigned_to
    if responsible is not None and responsible.delegation_id != delegation.pk:
        responsible = None
    entry = TubeEntry(
        source_task=task, delegation=delegation, channel=TubeEntry.Channel.DELEGATION,
        origin=TubeEntry.Origin.INTERNAL, title=task.title, notes=task.description or "",
        responsible=responsible, requester="Agenda municipal",
        request_date=min(timezone.localdate(task.created_at), task.due_date),
        due_date=task.due_date, status=STATUS_MAP.get(task.status, TubeEntry.Status.PENDING),
    )
    entry.full_clean()
    entry.save()
    TubeStatusChange.objects.create(
        entry=entry, kind=TubeStatusChange.Kind.CREATED, changed_by=user,
        to_value=entry.get_status_display(), notes=f"Ingresada desde {task.code}.",
    )
    return entry, True


def asignar_seguimiento_en_tubo(entry, task, user):
    """Vincula una tarea nueva a la gestión bloqueada y registra la asignación."""
    from sgr_core.models import Period

    if entry.intake_period_id is None:
        entry.intake_period = Period.alive.filter(
            start_date__lte=entry.request_date, end_date__gte=entry.request_date,
        ).order_by("-start_date", "-pk").first()
    task.save()
    entry.source_task = task
    entry.responsible = task.assigned_to
    entry.due_date = task.due_date
    entry.save(update_fields=["source_task", "responsible", "due_date", "intake_period", "updated_at"])
    TubeStatusChange.objects.create(
        entry=entry, kind=TubeStatusChange.Kind.REASSIGN, changed_by=user,
        to_value=task.assigned_to.full_name, notes=f"Se asignó la tarea {task.code}.",
    )
    return task


@transaction.atomic
def derivar_atencion_en_tubo(attention, user=None):
    """Crea una única gestión de seguimiento en el tubo desde una atención."""
    Attention.objects.select_for_update().get(pk=attention.pk)
    existing = TubeEntry.objects.filter(source_attention=attention).first()
    if existing is not None:
        return existing, False

    if attention.status in (Attention.AttentionStatus.RESOLVED, Attention.AttentionStatus.UNRESOLVED):
        raise ValidationError("Una atención resuelta o sin resolver no requiere derivación.")

    responsible = getattr(attention.responsible, "employee", None)
    status = (
        TubeEntry.Status.IN_PROGRESS
        if attention.status == Attention.AttentionStatus.IN_PROGRESS
        else TubeEntry.Status.PENDING
    )
    created_at = timezone.localtime(attention.created_at).date() if attention.created_at else timezone.localdate()
    description = (attention.description or "").strip()
    entry = TubeEntry(
        source_attention=attention,
        delegation=attention.delegation,
        channel=TubeEntry.Channel.DELEGATION,
        origin=TubeEntry.Origin.EXTERNAL,
        title=f"Seguimiento ATN {attention.number}: {description[:180]}",
        requester=attention.solicitante_name,
        territory=(attention.organization.territory if attention.organization_id else ""),
        responsible=responsible,
        request_date=created_at,
        support_area="",
        notes=f"Derivada desde la atención {attention.number}.",
        status=status,
        contact_phone=attention.neighbor.phone if attention.neighbor_id else "",
        organization=attention.organization,
        intake_period=attention.intake_period,
        carried_to_period=attention.carried_to_period,
        priority=attention.priority,
        priority_reason=attention.priority_reason,
    )
    entry.full_clean()
    entry.save()
    TubeStatusChange.objects.create(
        entry=entry,
        kind=TubeStatusChange.Kind.CREATED,
        changed_by=user,
        to_value=entry.get_status_display(),
        notes=f"Derivada desde la atención {attention.number}.",
    )
    return entry, True


@transaction.atomic
def guardar_evidencia_actividad(activity_id, uploaded_file, employee, user=None):
    """Registra evidencia y alinea actividad, tarea y tubo en una transacción."""
    task_id = Activity.alive.filter(pk=activity_id).values_list("task_id", flat=True).first()
    if task_id is None:
        raise Activity.DoesNotExist

    task = Task.alive.select_for_update().select_related("goal").get(pk=task_id)
    activity = Activity.alive.select_for_update().get(pk=activity_id, task_id=task.pk)
    entry = TubeEntry.alive.select_for_update().filter(source_task_id=task.pk).first()

    if task.status == "Completada" or (
        entry is not None
        and entry.status in (TubeEntry.Status.DONE, TubeEntry.Status.NOT_APPLICABLE)
    ):
        raise EvidenceSubmissionConflict(
            "La tarea ya está cerrada y no admite evidencias.",
            code="tarea_cerrada",
        )
    if Evidence.alive.filter(
        activity=activity,
        review_status__in=(ReviewStatus.PENDING, ReviewStatus.APPROVED),
    ).exists():
        raise EvidenceSubmissionConflict("La actividad ya tiene evidencia pendiente o aprobada.")

    validate_image_file(uploaded_file)
    uploaded_file.seek(0)
    evidence = Evidence(activity=activity, file=uploaded_file, submitted_by=employee)
    evidence.full_clean()
    evidence.save()

    if entry is None:
        entry, _ = vincular_tubo(task, user=user)
    if entry.status != TubeEntry.Status.IN_PROGRESS:
        previous = entry.get_status_display()
        entry.status = TubeEntry.Status.IN_PROGRESS
        entry.save(update_fields=["status", "updated_at"])
        TubeStatusChange.objects.create(
            entry=entry,
            kind=TubeStatusChange.Kind.STATUS,
            from_value=previous,
            to_value=entry.get_status_display(),
            notes=f"Evidencia recibida para {activity.code}.",
            changed_by=user if getattr(user, "is_authenticated", False) else None,
        )

    if task.status != "En Progreso":
        task.status = "En Progreso"
        task.save(update_fields=["status", "updated_at"])
    if activity.status != Activity.Status.IN_PROGRESS:
        activity.status = Activity.Status.IN_PROGRESS
        activity.save(update_fields=["status", "updated_at"])

    return evidence, entry
