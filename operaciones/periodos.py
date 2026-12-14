"""Períodos de medición: cierre de trimestre y traspaso con prioridad.

Regla del preview de implementación ("Cierre de Trimestre y Traspaso con
Prioridad"): al cerrar el trimestre, las solicitudes del tubo y las atenciones
que siguen abiertas pasan al siguiente trimestre marcadas como PRIORITARIAS y
generan un aviso visible en la barra superior y en Inicio.

RN-013 (Guía): un período cerrado no se modifica salvo reapertura autorizada
y auditada. La reapertura no quita las prioridades ya traspasadas.
"""

from calendar import monthrange
from datetime import date, timedelta

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from sgr_core.models import Period

MESES = ("Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic")
#: Estados abiertos de una solicitud del tubo y de una atención.
TUBO_ABIERTO = ("received", "pending", "in_progress")
ATENCION_ABIERTA = ("received", "in_progress")


def nombre_trimestre(inicio):
    """"Trimestre Ene-Mar 2027" para el trimestre que contiene ``inicio``."""
    q = (inicio.month - 1) // 3 + 1
    return f"Trimestre {MESES[3 * q - 3]}-{MESES[3 * q - 1]} {inicio.year}"


def fechas_trimestre(dia):
    """(inicio, fin, número) del trimestre calendario que contiene ``dia``."""
    q = (dia.month - 1) // 3 + 1
    inicio = date(dia.year, 3 * q - 2, 1)
    fin = date(dia.year, 3 * q, monthrange(dia.year, 3 * q)[1])
    return inicio, fin, q


def dias_computables(period):
    """Días hábiles (lunes a viernes) del período (RF-005)."""
    total, dia = 0, period.start_date
    while dia <= period.end_date:
        if dia.weekday() < 5:
            total += 1
        dia += timedelta(days=1)
    return total


def periodo_siguiente(period):
    """Período vivo que empieza después de ``period`` (o ``None``)."""
    return (
        Period.objects.filter(deleted_at__isnull=True, status="En curso", start_date__gt=period.end_date)
        .order_by("start_date", "pk").first()
    )


def periodo_anterior(period):
    """Período más cercano que termina antes del inicio del seleccionado."""
    return Period.alive.filter(end_date__lt=period.start_date).order_by("-end_date", "-pk").first()


def tubos_originados_en(period):
    """Período de la meta para tareas vinculadas y fecha para solicitudes directas."""
    return Q(intake_period=period) | Q(intake_period__isnull=True, source_task__goal__period=period) | Q(
        source_task__isnull=True, intake_period__isnull=True, request_date__range=(period.start_date, period.end_date),
    )


def tubos_del_periodo(period):
    return (Q(carried_to_period__isnull=True) & tubos_originados_en(period)) | Q(carried_to_period=period)


def tubos_visibles_en(period):
    current = tubos_del_periodo(period)
    if period.status == "Cerrado":
        return current
    prior = Q(carried_to_period__end_date__lt=period.start_date) | (
        Q(carried_to_period__isnull=True) & (
            Q(intake_period__end_date__lt=period.start_date)
            | Q(intake_period__isnull=True, source_task__goal__period__end_date__lt=period.start_date)
            | Q(intake_period__isnull=True, source_task__isnull=True, request_date__lt=period.start_date)
        )
    )
    return current | (Q(status__in=TUBO_ABIERTO) & prior)


def atenciones_ingresadas_en(period):
    from operaciones.rules import day_bounds

    inicio, _ = day_bounds(period.start_date)
    _, fin = day_bounds(period.end_date)
    return Q(intake_period=period) | Q(intake_period__isnull=True, created_at__gte=inicio, created_at__lt=fin)


def atenciones_del_periodo(period):
    return (Q(carried_to_period__isnull=True) & atenciones_ingresadas_en(period)) | Q(carried_to_period=period)


def pendientes(period, delegation_ids=None):
    """(tubos, atenciones) abiertos del período.

    Tubos: solicitados dentro del período o traspasados a él. Atenciones:
    ingresadas dentro del período y aún abiertas.
    """
    from operaciones.models import Attention, TubeEntry

    tubos = TubeEntry.alive.filter(source_task__deleted_at__isnull=True, status__in=TUBO_ABIERTO).filter(
        tubos_visibles_en(period)
    )
    atenciones = Attention.alive.filter(atenciones_del_periodo(period), status__in=ATENCION_ABIERTA)
    if delegation_ids is not None:
        tubos = tubos.filter(delegation_id__in=delegation_ids)
        atenciones = atenciones.filter(delegation_id__in=delegation_ids)
    return tubos, atenciones


def traspasar_tubo(entrada, origen, destino, user):
    """Mueve la gestión bloqueada preservando su tarea, plazo y evidencias."""
    from operaciones.models import PeriodTransfer, Task, TubeStatusChange

    PeriodTransfer.objects.create(
        origin=origen, destination=destino, delegation_id=entrada.delegation_id,
        code=entrada.code, description=entrada.title, tube=entrada,
    )
    entrada.priority = True
    entrada.priority_reason = f"Traspaso con prioridad desde {origen.name}"
    entrada.carried_to_period = destino
    entrada.status = "pending"
    entrada.save(update_fields=["status", "priority", "priority_reason", "carried_to_period", "updated_at"])
    if entrada.source_task_id:
        Task.alive.filter(pk=entrada.source_task_id).exclude(status="Completada").update(status="Pendiente")
    TubeStatusChange.objects.create(
        entry=entrada, kind=TubeStatusChange.Kind.PRIORITY, from_value=origen.name[:80],
        to_value=destino.name[:80], notes=entrada.priority_reason, changed_by=user,
    )


@transaction.atomic
def cerrar_trimestre(period, destino, user):
    """Cierra ``period`` y traspasa sus pendientes a ``destino`` con prioridad.

    Devuelve ``{"tubos": n, "atenciones": m, "avisos": k}``.
    """
    from operaciones.models import Notice, PeriodTransfer, Task, TubeEntry
    from operaciones.resultados_metas import capturar_resultados
    from operaciones.tareas_tubos import vincular_tubo

    locked = Period.objects.select_for_update().get(pk=period.pk)
    if locked.status == "Cerrado":
        raise ValueError(f"El período «{locked.name}» ya está cerrado.")
    destino = Period.alive.select_for_update().get(pk=destino.pk)
    if destino.status != "En curso":
        raise ValueError("El período de destino debe estar abierto.")
    if destino.pk == locked.pk or destino.start_date <= locked.end_date:
        raise ValueError("El período de destino debe ser posterior al que se cierra.")

    # Las tareas antiguas pueden preceder a la vinculación automática con el tubo.
    for task in Task.alive.filter(goal__period=locked, goal__deleted_at__isnull=True,
                                  tube_entry__isnull=True).exclude(status="Completada"):
        vincular_tubo(task, user=user, buscar_migracion_anterior=True)
    capturar_resultados(locked)
    tubos, atenciones = pendientes(locked)
    motivo = f"Traspaso con prioridad desde {locked.name}"
    por_delegacion = {}
    def registrar(delegation_id, code, description, **referencia):
        PeriodTransfer.objects.create(
            origin=locked, destination=destino, delegation_id=delegation_id,
            code=code, description=description, **referencia,
        )
        return por_delegacion.setdefault(delegation_id, [0, 0])

    n_tubos = n_atenciones = 0
    for entrada in tubos.select_for_update():
        traspasar_tubo(entrada, locked, destino, user)
        if entrada.channel != TubeEntry.Channel.LETTERS:
            por_delegacion.setdefault(entrada.delegation_id, [0, 0])[0] += 1
        n_tubos += 1

    for atencion in atenciones.select_for_update():
        registrar(atencion.delegation_id, atencion.number, atencion.description, attention=atencion)[1] += 1
        atencion.carried_to_period = destino
        atencion.status = "received"
        atencion.priority = True
        atencion.priority_reason = motivo
        atencion.save(update_fields=["status", "priority", "priority_reason", "carried_to_period", "updated_at"])
        n_atenciones += 1

    destino.activated_at = timezone.now()
    destino.save(update_fields=["activated_at", "updated_at"])
    locked.status = "Cerrado"
    locked.save(update_fields=["status", "updated_at"])

    avisos = 0
    for delegation_id, (nt, na) in por_delegacion.items():
        if not nt and not na:
            continue
        partes = []
        if nt:
            partes.append(f"{nt} solicitud{'es' if nt != 1 else ''} del tubo")
        if na:
            partes.append(f"{na} atenci{'ones' if na != 1 else 'ón'}")
        Notice.objects.create(
            kind=Notice.Kind.TRANSFER, delegation_id=delegation_id, created_by=user,
            title=f"Traspaso a {destino.name}: {' y '.join(partes)} con prioridad",
            text=(
                f"Al cerrar {locked.name} quedaron abiertas {' y '.join(partes)}. Pasan a "
                f"{destino.name} marcadas como PRIORITARIAS: revísalas primero."
            ),
            url="/cumplimiento/tubos/?prio=1" if nt else "/atenciones/",
        )
        avisos += 1
    if not por_delegacion:
        Notice.objects.create(
            kind=Notice.Kind.TRANSFER, created_by=user,
            title=f"{locked.name} cerrado sin pendientes",
            text=f"No quedaron solicitudes ni atenciones abiertas. El trimestre vigente es {destino.name}.",
        )
        avisos = 1
    return {"tubos": n_tubos, "atenciones": n_atenciones, "avisos": avisos}


@transaction.atomic
def reabrir(period):
    """Reabre un período cerrado (la auditoría la registra la vista)."""
    locked = Period.objects.select_for_update().get(pk=period.pk)
    if locked.status != "Cerrado":
        raise ValueError(f"El período «{locked.name}» no está cerrado.")
    locked.status = "En curso"
    locked.save(update_fields=["status", "updated_at"])
    return locked
