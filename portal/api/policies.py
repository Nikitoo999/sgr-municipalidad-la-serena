"""Autorización de compromisos y tareas para la API móvil."""

from django.db.models import F, Q

from operaciones.models import TubeEntry
from portal.access import get_access
from portal.tubes_views import tubos_del_alcance


def letter_task_scope(request):
    from portal.agenda_views import tareas_del_alcance

    if not get_access(request).can("tasks", "view"):
        return TubeEntry.alive.none()
    return TubeEntry.alive.filter(
        channel=TubeEntry.Channel.LETTERS,
        source_task__in=tareas_del_alcance(request).filter(assigned_to__user=request.user),
        delegation_id=F("source_task__goal__delegation_id"),
    )


def mobile_tube_scope(request, *, agenda=False):
    tubes = tubos_del_alcance(request)
    role = get_access(request).role
    if role and role.scope == "own_records":
        tubes = tubes.filter(
            Q(source_task__assigned_to__user=request.user)
            | Q(source_task__isnull=True, responsible__user=request.user)
        )
    if agenda:
        return TubeEntry.alive.filter(Q(pk__in=tubes) | Q(pk__in=letter_task_scope(request)))
    return tubes


def entry_in_mobile_scope(request, entry):
    return (
        get_access(request).can("achievements", "view")
        and mobile_tube_scope(request).filter(pk=entry.pk).exists()
    )


def can_read_task_evidence(request, entry):
    from portal.access import can_access_letters

    if entry.channel == TubeEntry.Channel.LETTERS:
        if can_access_letters(request.user):
            from portal.tubes_views import letters_tubos_del_alcance

            return letters_tubos_del_alcance(request).filter(pk=entry.pk).exists()
        return letter_task_scope(request).filter(pk=entry.pk).exists()
    return entry_in_mobile_scope(request, entry)


def can_submit_task_evidence(request, task):
    info = get_access(request)
    if task is None or not (
        info.can("tasks", "view") or info.can("tasks", "edit")
    ):
        return False

    employee = getattr(request.user, "employee", None)
    assigned = bool(employee and task.assigned_to_id == employee.pk)
    return assigned or info.can("tasks", "edit")
