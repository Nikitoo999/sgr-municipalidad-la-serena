"""Autorización de compromisos y tareas para la API móvil."""

from django.db.models import F

from portal.access import get_access
from portal.tubes_views import tubos_del_alcance


def letter_task_scope(request):
    from operaciones.models import TubeEntry
    from portal.agenda_views import tareas_del_alcance

    if not get_access(request).can("tasks", "view"):
        return TubeEntry.alive.none()
    return TubeEntry.alive.filter(
        channel=TubeEntry.Channel.LETTERS,
        source_task__in=tareas_del_alcance(request).filter(assigned_to__user=request.user),
        delegation_id=F("source_task__goal__delegation_id"),
    )


def entry_in_mobile_scope(request, entry):
    return (
        get_access(request).can("achievements", "view")
        and tubos_del_alcance(request).filter(pk=entry.pk).exists()
    )


def can_read_task_evidence(request, entry):
    from operaciones.models import TubeEntry
    from portal.access import can_access_letters

    if entry.channel == TubeEntry.Channel.LETTERS:
        if can_access_letters(request.user):
            from portal.tubes_views import letters_tubos_del_alcance

            return letters_tubos_del_alcance(request).filter(pk=entry.pk).exists()
        return letter_task_scope(request).filter(pk=entry.pk).exists()
    if not entry_in_mobile_scope(request, entry):
        return False
    info = get_access(request)
    return (info.role.scope != "own_records" or
            entry.source_task.assigned_to_id == getattr(getattr(request.user, "employee", None), "pk", None))


def can_submit_task_evidence(request, task):
    info = get_access(request)
    if task is None or not (
        info.can("tasks", "view") or info.can("tasks", "edit")
    ):
        return False

    employee = getattr(request.user, "employee", None)
    assigned = bool(employee and task.assigned_to_id == employee.pk)
    return assigned or info.can("tasks", "edit")
