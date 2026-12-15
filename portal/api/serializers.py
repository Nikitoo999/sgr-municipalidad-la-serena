"""Serializadores de la API móvil (JSON).

Convierte los modelos del dominio en diccionarios listos para JsonResponse.
"""

from datetime import date, datetime, timedelta
from django.db.models import Prefetch
from django.utils import timezone

from operaciones.models import Activity, Evidence, ReviewStatus, TubeEntry
from portal.api.files import evidence_storage_name


AGENDA_STATUSES = {
    "Pendiente": TubeEntry.Status.PENDING,
    "En Progreso": TubeEntry.Status.IN_PROGRESS,
    "Completada": TubeEntry.Status.DONE,
}


def _iso_date(value):
    if isinstance(value, date):
        return value.isoformat()
    return None


def _iso_datetime(value):
    if isinstance(value, datetime):
        return timezone.localtime(value).isoformat()
    return None


def _status_label(status):
    labels = {
        "received": "Ingresado",
        "pending": "Pendiente",
        "in_progress": "En proceso",
        "done": "Realizado",
        "not_applicable": "No aplica",
    }
    return labels.get(status, status)


def serialize_entry(entry, include_activities=False, include_history=False, include_comments=False,
                    *, can_edit=False, can_submit=False):
    """Serializa una TubeEntry para la API móvil.

    Campos clave para la PWA:
    - id, code, title, status, status_label
    - due_date (fecha de compromiso)
    - request_date, created_at, updated_at, completed_at
    - responsible_name, delegation_name, channel
    - verification_code, proof_image_url
    - es_tarea (tiene source_task)
    - puede_cerrar, motivo_no_cerrable
    - vencida, proxima_a_vencer
    """
    private = entry.channel == TubeEntry.Channel.LETTERS
    task = entry.source_task if private else None
    path = "agenda" if private else "compromisos"
    hoy = timezone.localdate()
    due = entry.due_date
    abierta = entry.status in (
        TubeEntry.Status.RECEIVED,
        TubeEntry.Status.PENDING,
        TubeEntry.Status.IN_PROGRESS,
    )
    vencida = bool(due and abierta and due < hoy)
    proxima = bool(due and abierta and hoy <= due <= hoy + timedelta(days=3))

    # Determina si puede cerrar y por qué no
    puede_cerrar = False
    motivo_no_cerrable = ""
    if entry.status == TubeEntry.Status.DONE:
        puede_cerrar = False
        motivo_no_cerrable = "Ya está cerrado."
    elif entry.source_task_id:
        # Compromiso de una tarea: nunca se cierra desde el móvil
        puede_cerrar = False
        motivo_no_cerrable = "Los compromisos de tarea se cierran con la aprobación final de actividades."
    else:
        puede_cerrar = can_edit

    data = {
        "id": entry.pk,
        "code": task.code if task else entry.code,
        "title": task.title if task else entry.title,
        "status": entry.status,
        "status_label": _status_label(entry.status),
        "due_date": _iso_date(entry.due_date),
        "request_date": None if private else _iso_date(entry.request_date),
        "origin_period": task.goal.period.name if task else entry.origin_period_label,
        "priority": entry.priority,
        "puede_subir_evidencia": can_submit and abierta and (
            not entry.source_task_id or entry.source_task.status != "Completada"
        ),
        "created_at": _iso_datetime(entry.created_at),
        "updated_at": _iso_datetime(entry.updated_at),
        "completed_at": _iso_datetime(entry.completed_at),
        "responsible_name": entry.responsible.full_name if entry.responsible else "Sin asignar",
        "delegation_name": entry.delegation.name if entry.delegation else "",
        "channel": entry.channel,
        "verification_code": None if private else entry.verification_code,
        "proof_image_url": (
            f"/api/v1/compromisos/{entry.pk}/foto/"
            if entry.proof_image and not private else None
        ),
        "es_tarea": bool(entry.source_task_id),
        "tarea_completada": bool(entry.source_task_id and entry.source_task.status == "Completada"),
        "puede_cerrar": puede_cerrar,
        "motivo_no_cerrable": motivo_no_cerrable,
        "vencida": vencida,
        "proxima_a_vencer": proxima,
        "requester": entry.requester,
        "territory": entry.territory,
        "support_area": entry.support_area,
        "notes": entry.notes,
        "letter_number": entry.letter_number,
        "contact_phone": entry.contact_phone,
        "organization": entry.organization.name if entry.organization else "",
    }

    if private:
        for field in ("channel", "requester", "territory", "support_area", "letter_number",
                      "contact_phone", "organization", "created_at", "updated_at", "completed_at"):
            data.pop(field, None)
        data["notes"] = task.description
        include_history = include_comments = False

    if include_activities and entry.source_task_id:
        data["actividades"] = serialize_activities(entry.source_task_id, f"/api/v1/{path}/{entry.pk}/")

    if include_history:
        data["historial"] = [
            {
                "kind": h.kind,
                "kind_label": h.get_kind_display(),
                "from_value": h.from_value,
                "to_value": h.to_value,
                "notes": h.notes,
                "changed_by": h.changed_by.get_full_name() or h.changed_by.username if h.changed_by else "Sistema",
                "created_at": _iso_datetime(h.created_at),
            }
            for h in entry.history.select_related("changed_by").all()
        ]

    if include_comments:
        data["comentarios"] = [
            {
                "author": c.author.get_full_name() or c.author.username,
                "text": c.text,
                "created_at": _iso_datetime(c.created_at),
            }
            for c in entry.comments.filter(deleted_at__isnull=True).select_related("author")
        ]

    return data


def serialize_activities(task_id, base_path):
    evidences = Evidence.alive.order_by("pk")
    activities = Activity.alive.filter(task_id=task_id).prefetch_related(
        Prefetch("evidences", queryset=evidences),
    ).order_by("pk")
    return [
        {
            "id": a.pk,
            "code": a.code,
            "name": a.name,
            "status": a.status,
            "status_label": a.get_status_display(),
            "execution_date": _iso_date(a.execution_date),
            "contact_name": a.contact_name,
            "contact_phone": a.contact_phone,
            "admite_evidencia": not any(
                ev.review_status in (ReviewStatus.PENDING, ReviewStatus.APPROVED)
                for ev in a.evidences.all()
            ),
            "evidencias": [
                {
                    "id": evidence.pk,
                    "file_url": (
                        f"{base_path}evidencias/{evidence.pk}/"
                        if evidence_storage_name(evidence) else None
                    ),
                    "is_validated": evidence.is_validated,
                    "review_status": evidence.review_status,
                    "review_status_label": evidence.get_review_status_display(),
                    "created_at": _iso_datetime(evidence.created_at),
                }
                for evidence in a.evidences.all()
            ],
        }
        for a in activities
    ]


def serialize_agenda_task(task, *, detail=False, can_submit=False):
    """Tarea anterior a la vinculación automática con el tubo."""
    endpoint = f"tareas/{task.pk}"
    status = AGENDA_STATUSES[task.status]
    today = timezone.localdate()
    open_task = status != TubeEntry.Status.DONE
    result = {
        "id": task.pk,
        "ruta": endpoint,
        "code": task.code,
        "title": task.title,
        "notes": task.description,
        "status": status,
        "status_label": _status_label(status),
        "due_date": _iso_date(task.due_date),
        "origin_period": task.goal.period.name,
        "responsible_name": task.assigned_to.full_name if task.assigned_to else "Sin asignar",
        "delegation_name": task.goal.delegation.name,
        "es_tarea": True,
        "puede_cerrar": False,
        "puede_subir_evidencia": can_submit and open_task,
        "vencida": open_task and task.due_date < today,
        "proxima_a_vencer": open_task and today <= task.due_date <= today + timedelta(days=3),
    }
    if detail:
        result["actividades"] = serialize_activities(task.pk, f"/api/v1/agenda/{endpoint}/")
    return result
