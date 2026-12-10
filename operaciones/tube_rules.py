"""Reglas de negocio del tubo de compromisos.

Se centralizan aquí para que el tablero, la ficha del compromiso, las
alertas y las pruebas usen exactamente la misma lógica (igual que
``operaciones.rules`` para las atenciones):

- **Estados**: un compromiso abierto (Ingresado, Pendiente, En proceso) se
  mueve libremente entre esos tres estados. «Realizado» se alcanza solo
  cerrando con foto y código de verificación; «No aplica» es un cierre que
  exige motivo. Un compromiso cerrado no cambia de estado: primero se
  reabre, también con motivo.
- **Responsables**: la primera asignación no exige motivo; la reasignación
  sí (vacaciones, licencia, carga; HU-15). El responsable debe ser un
  funcionario activo de la misma delegación.
- **Vencimientos** (RF-019): vencido = abierto con compromiso anterior a hoy;
  próximo a vencer = abierto y vence dentro de ``DUE_SOON_DAYS`` días.
  Reprogramar exige motivo y una fecha desde hoy.
- **Evidencias**: archivos (PDF o imagen) del avance, solo mientras el
  compromiso está abierto y hasta ``MAX_EVIDENCES`` vigentes (pendientes o
  aprobadas). Las sube el responsable o quien edita el tubo. Las solicitudes
  que nacen de una tarea de la agenda usan las evidencias de cada actividad.
- **Validación**: aprueba, rechaza o pide corrección un verificador
  (Delegado o superior, ``rules.is_verifier``) que no subió la evidencia ni
  es el responsable del compromiso (segregación de funciones). Rechazar o
  pedir corrección exige observación.
- **Cierre**: no se cierra como Realizado mientras haya evidencias
  pendientes de validación.

Las funciones ``*_error`` devuelven el motivo por el que no se puede hacer
la acción, o una cadena vacía si se puede.
"""

from datetime import timedelta

from django.db.models import Count, Q
from django.utils import timezone

from . import rules

RECEIVED = "received"
PENDING = "pending"
IN_PROGRESS = "in_progress"
DONE = "done"
NOT_APPLICABLE = "not_applicable"
#: Resultados de la validación de una evidencia (``ReviewStatus``).
REVIEW_PENDING = "pending"
REVIEW_APPROVED = "approved"

#: Estados en que el compromiso sigue abierto.
OPEN_STATUSES = (RECEIVED, PENDING, IN_PROGRESS)
#: Estados de cierre: solo salen de ahí reabriendo con motivo.
CLOSED_STATUSES = (DONE, NOT_APPLICABLE)
#: Estado al que vuelve un compromiso reabierto.
REOPEN_TARGET = {DONE: IN_PROGRESS, NOT_APPLICABLE: PENDING}
#: Largo mínimo de un motivo (reasignar, reprogramar, No aplica, reabrir).
REASON_MIN = 5
#: Días antes del compromiso en que se considera "próximo a vencer".
DUE_SOON_DAYS = 3
#: Evidencias vigentes (pendientes o aprobadas) por compromiso.
MAX_EVIDENCES = 10
#: Largo mínimo de la descripción de una evidencia.
EVIDENCE_DESCRIPTION_MIN = 5
#: Filtros de plazo del tablero: clave de la URL -> etiqueta.
DUE_FILTERS = {
    "vencidos": "Vencidos",
    "proximos": "Próximos a vencer",
    "sin_fecha": "Sin fecha de compromiso",
}


def clean_text(value, limit=500):
    """Texto en una línea, sin espacios repetidos y con largo máximo."""
    return " ".join((value or "").split())[:limit]


def is_open(entry):
    return entry.status in OPEN_STATUSES


def is_responsible(entry, user):
    """¿``user`` es el responsable del compromiso?"""
    return bool(entry.responsible_id) and entry.responsible.user_id == getattr(user, "pk", None)


# ---------------------------------------------------------------------------
# Estados y cierre
# ---------------------------------------------------------------------------


def status_change_error(entry, new_status, notes=""):
    """Motivo por el que no se puede pasar ``entry`` a ``new_status``."""
    if entry.status == DONE:
        return f"{entry.code} ya está realizada."
    if entry.status == NOT_APPLICABLE:
        return f"{entry.code} está cerrada como «No aplica»: reábrela para cambiar su estado."
    if new_status not in OPEN_STATUSES + (NOT_APPLICABLE,):
        return "Estatus no válido. Para marcar como Realizado hay que cerrar con foto y código."
    if new_status == NOT_APPLICABLE:
        if entry.source_task_id:
            return "La tarea se cierra mediante la aprobación final."
        if len(clean_text(notes)) < REASON_MIN:
            return "Indica el motivo por el que la solicitud no aplica (al menos 5 caracteres)."
    return ""


def closure_error(entry, pending_evidences=0):
    """Motivo por el que no se puede cerrar ``entry`` como Realizado."""
    if entry.status == DONE:
        return f"{entry.code} ya está realizada."
    if entry.status == NOT_APPLICABLE:
        return f"{entry.code} está cerrada como «No aplica»: reábrela antes de cerrarla como realizada."
    if pending_evidences:
        plural = "s" if pending_evidences != 1 else ""
        return (
            f"{entry.code} tiene {pending_evidences} evidencia{plural} pendiente{plural} de "
            "validación: hay que revisarlas antes de cerrar."
        )
    return ""


def reopen_error(entry, notes):
    """Motivo por el que no se puede reabrir ``entry``."""
    if entry.source_task_id:
        return "Las solicitudes que vienen de una tarea se gestionan desde la agenda."
    if entry.status not in CLOSED_STATUSES:
        return f"{entry.code} sigue abierta."
    if len(clean_text(notes)) < REASON_MIN:
        return "Indica el motivo de la reapertura (al menos 5 caracteres)."
    return ""


def edit_error(entry):
    """Motivo por el que no se pueden editar los datos de ``entry``."""
    if entry.source_task_id:
        return "Los datos de una tarea de la agenda se editan en la agenda."
    if not is_open(entry):
        return f"{entry.code} está cerrada: reábrela para editar sus datos."
    return ""


# ---------------------------------------------------------------------------
# Responsables y vencimientos
# ---------------------------------------------------------------------------


def assignment_error(entry, employee, notes):
    """Motivo por el que no se puede asignar o reasignar ``entry`` a ``employee``.

    ``employee`` llega ya filtrado (activo y de la misma delegación) o ``None``.
    Asignar por primera vez no exige motivo; reasignar sí.
    """
    if not is_open(entry):
        return f"{entry.code} ya no está abierta: no se puede reasignar."
    if employee is None:
        return "Elige un funcionario activo de la misma delegación."
    if entry.responsible_id and len(clean_text(notes)) < REASON_MIN:
        return "Indica el motivo de la reasignación (vacaciones, licencia, carga...)."
    return ""


def reschedule_error(entry, new_date, notes, today=None):
    """Motivo por el que no se puede reprogramar el compromiso a ``new_date``."""
    today = today or timezone.localdate()
    if not is_open(entry):
        return f"{entry.code} ya no está abierta: no se puede reprogramar."
    if new_date is None:
        return "Indica la nueva fecha de compromiso."
    if new_date < entry.request_date:
        return "La nueva fecha no puede ser anterior a la fecha de solicitud."
    if new_date < today:
        return "La nueva fecha de compromiso no puede ser anterior a hoy."
    if entry.due_date and new_date == entry.due_date:
        return "La nueva fecha es igual a la fecha de compromiso actual."
    if len(clean_text(notes)) < REASON_MIN:
        return "Indica el motivo de la reprogramación (y avisa al usuario)."
    return ""


def filter_by_due(queryset, key, today=None):
    """Filtra por plazo: ``vencidos``, ``proximos`` o ``sin_fecha`` (solo abiertos)."""
    if key not in DUE_FILTERS:
        return queryset
    today = today or timezone.localdate()
    abiertos = queryset.filter(status__in=OPEN_STATUSES)
    if key == "vencidos":
        return abiertos.filter(due_date__lt=today)
    if key == "proximos":
        return abiertos.filter(due_date__gte=today, due_date__lte=today + timedelta(days=DUE_SOON_DAYS))
    return abiertos.filter(due_date__isnull=True)


def due_counts(queryset, today=None):
    """Compromisos abiertos vencidos, próximos a vencer y sin fecha (una consulta)."""
    today = today or timezone.localdate()
    return queryset.filter(status__in=OPEN_STATUSES).aggregate(
        vencidos=Count("pk", filter=Q(due_date__lt=today)),
        proximos=Count("pk", filter=Q(due_date__gte=today, due_date__lte=today + timedelta(days=DUE_SOON_DAYS))),
        sin_fecha=Count("pk", filter=Q(due_date__isnull=True)),
    )


# ---------------------------------------------------------------------------
# Evidencias y su validación
# ---------------------------------------------------------------------------


def can_upload_evidence(entry, user, can_edit):
    """El responsable del compromiso o quien edita el tubo."""
    return bool(can_edit) or is_responsible(entry, user)


def active_evidences(entry):
    """Evidencias que cuentan para el máximo: pendientes o aprobadas."""
    return entry.evidences.filter(deleted_at__isnull=True, review_status__in=(REVIEW_PENDING, REVIEW_APPROVED))


def evidence_upload_error(entry, user, can_edit):
    """Motivo por el que ``user`` no puede adjuntar una evidencia a ``entry``."""
    if entry.source_task_id:
        return "Las solicitudes que vienen de una tarea usan las evidencias de cada actividad."
    if not is_open(entry):
        return f"{entry.code} está cerrada: reábrela para adjuntar evidencias."
    if not can_upload_evidence(entry, user, can_edit):
        return "Solo el responsable del compromiso o quien edita el tubo adjunta evidencias."
    if active_evidences(entry).count() >= MAX_EVIDENCES:
        return (
            f"{entry.code} ya tiene {MAX_EVIDENCES} evidencias vigentes: quita una pendiente "
            "antes de subir otra."
        )
    return ""


def evidence_removal_error(evidence, user, can_edit):
    """Motivo por el que ``user`` no puede quitar la evidencia."""
    if evidence.review_status != REVIEW_PENDING:
        return "Solo se quitan evidencias pendientes: las revisadas quedan como respaldo."
    if not is_open(evidence.entry):
        return f"{evidence.entry.code} está cerrada."
    if not (can_edit or evidence.uploaded_by_id == getattr(user, "pk", None)):
        return "Solo quien subió la evidencia o quien edita el tubo puede quitarla."
    return ""


def can_review_evidence(evidence, user):
    """Verificador que no subió la evidencia ni es el responsable del compromiso."""
    return (
        rules.is_verifier(user)
        and evidence.uploaded_by_id != getattr(user, "pk", None)
        and not is_responsible(evidence.entry, user)
    )


def evidence_review_error(evidence, user, decision, notes):
    """Motivo por el que ``user`` no puede registrar la decisión ("" si puede)."""
    if decision not in rules.REVIEW_DECISIONS:
        return "Decisión de validación no válida."
    if evidence.review_status != REVIEW_PENDING:
        return "La validación de esta evidencia ya está registrada."
    if not rules.is_verifier(user):
        return "Solo el delegado o un rol superior valida evidencias."
    if evidence.uploaded_by_id == getattr(user, "pk", None):
        return "No puedes validar una evidencia que subiste tú (segregación de funciones)."
    if is_responsible(evidence.entry, user):
        return "No puedes validar evidencias de un compromiso a tu cargo (segregación de funciones)."
    if decision != REVIEW_APPROVED and len(clean_text(notes)) < rules.REVIEW_NOTES_MIN:
        return "Indica la observación para el responsable (al menos 5 caracteres)."
    return ""


def apply_evidence_review(evidence, user, decision, notes):
    """Guarda la decisión del verificador en la evidencia."""
    evidence.review_status = decision
    evidence.reviewed_by = user
    evidence.reviewed_at = timezone.now()
    evidence.review_notes = clean_text(notes)
    evidence.save(update_fields=["review_status", "reviewed_by", "reviewed_at", "review_notes", "updated_at"])
    return evidence
