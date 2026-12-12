"""Autorización de compromisos y tareas para la API móvil."""

from portal.access import get_access
from portal.tubes_views import reviewable_tubes


def entry_in_mobile_scope(request, entry):
    info = get_access(request)
    if not info.can("achievements", "view"):
        return False
    if not reviewable_tubes(request).filter(pk=entry.pk).exists():
        return False

    if entry.source_task_id:
        task = entry.source_task
        if task.goal.delegation_id != entry.delegation_id:
            return False
        if info.role and info.role.scope == "own_records":
            employee = getattr(request.user, "employee", None)
            return bool(employee and task.assigned_to_id == employee.pk)
    return True


def can_submit_task_evidence(request, entry):
    info = get_access(request)
    if not entry.source_task_id or not (
        info.can("tasks", "view") or info.can("tasks", "edit")
    ):
        return False

    employee = getattr(request.user, "employee", None)
    assigned = bool(employee and entry.source_task.assigned_to_id == employee.pk)
    return assigned or info.can("tasks", "edit")
