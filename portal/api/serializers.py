"""Serializadores de la API móvil (JSON).

Convierte los modelos del dominio en diccionarios listos para JsonResponse.
"""

from datetime import date, datetime
from django.utils import timezone

from operaciones.models import TubeEntry, TubeStatusChange, RecordComment, Activity, Evidence
from portal.api.files import evidence_storage_name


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


def serialize_entry(entry, include_activities=False, include_history=False, include_comments=False):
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
    hoy = timezone.localdate()
    due = entry.due_date
    abierta = entry.status in (
        TubeEntry.Status.RECEIVED,
        TubeEntry.Status.PENDING,
        TubeEntry.Status.IN_PROGRESS,
    )
    vencida = bool(due and abierta and due < hoy)
    proxima = bool(due and abierta and hoy <= due <= hoy + __import__("datetime").timedelta(days=3))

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
        puede_cerrar = True

    data = {
        "id": entry.pk,
        "code": entry.code,
        "title": entry.title,
        "status": entry.status,
        "status_label": _status_label(entry.status),
        "due_date": _iso_date(entry.due_date),
        "request_date": _iso_date(entry.request_date),
        "created_at": _iso_datetime(entry.created_at),
        "updated_at": _iso_datetime(entry.updated_at),
        "completed_at": _iso_datetime(entry.completed_at),
        "responsible_name": entry.responsible.full_name if entry.responsible else "Sin asignar",
        "delegation_name": entry.delegation.name if entry.delegation else "",
        "channel": entry.channel,
        "verification_code": entry.verification_code,
        "proof_image_url": (
            f"/api/v1/compromisos/{entry.pk}/foto/"
            if entry.proof_image else None
        ),
        "es_tarea": bool(entry.source_task_id),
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

    if include_activities and entry.source_task_id:
        from django.db.models import Prefetch
        from operaciones.models import Activity as Act

        evidences = Evidence.alive.filter(deleted_at__isnull=True).order_by("pk")
        activities = Act.objects.filter(task_id=entry.source_task_id).prefetch_related(
            Prefetch("evidences", queryset=evidences),
        ).order_by("pk")
        data["actividades"] = [
            {
                "id": a.pk,
                "code": a.code,
                "name": a.name,
                "status": a.status,
                "status_label": a.get_status_display(),
                "execution_date": _iso_date(a.execution_date),
                "contact_name": a.contact_name,
                "contact_phone": a.contact_phone,
                "evidencias": [
                    {
                        "id": evidence.pk,
                        "file_url": (
                            f"/api/v1/compromisos/{entry.pk}/evidencias/{evidence.pk}/"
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
