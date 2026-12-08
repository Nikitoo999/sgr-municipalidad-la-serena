"""Asignación y selección de la matriz que utiliza el motor de cumplimiento."""

from collections import defaultdict

from django.db import transaction
from django.db.models import Prefetch

from operaciones.models import Employee, EmployeeGoalAssignment
from sgr_core.models import Period, PositionItemGoal


def asignaciones_del_periodo(period):
    return EmployeeGoalAssignment.alive.filter(period=period).select_related("item", "position", "delegation").order_by("item__code")


def con_asignaciones(employees, period):
    return employees.prefetch_related(Prefetch(
        "goal_assignments", queryset=asignaciones_del_periodo(period), to_attr="period_goal_assignments",
    ))


def matrices_del_periodo(period):
    matrices = defaultdict(list)
    for goal in PositionItemGoal.alive.filter(period=period).select_related("item").order_by("item__code"):
        matrices[goal.position_id].append(goal)
    return matrices


def metas_del_funcionario(employee, period, *, delegation_id=None, matrices=None):
    """Una matriz explícita tiene precedencia sobre la heredada del cargo."""
    assigned = getattr(employee, "period_goal_assignments", None)
    if assigned is None:
        assigned = list(asignaciones_del_periodo(period).filter(employee=employee))
    if assigned:
        return [goal for goal in assigned if delegation_id in (None, goal.delegation_id)]
    if matrices is not None:
        return matrices.get(employee.position_id, [])
    return list(PositionItemGoal.alive.filter(
        period=period, position_id=employee.position_id,
    ).select_related("item").order_by("item__code"))


def empleados_asignables():
    return Employee.alive.filter(
        user__is_active=True, position__is_evaluated=True, position__status="Activo",
        position__deleted_at__isnull=True,
    )


@transaction.atomic
def asignar_matriz(period, position, delegation, *, employee=None):
    """Fija una matriz para un funcionario o para el cargo en una delegación."""
    period = Period.alive.select_for_update().get(pk=period.pk)
    if period.status == "Cerrado":
        raise ValueError("El período está cerrado.")
    matrix = list(PositionItemGoal.alive.filter(period=period, position=position))
    if not matrix:
        raise ValueError("El cargo no tiene metas configuradas en ese período.")
    employees = empleados_asignables().filter(position=position, delegation=delegation)
    if employee is not None:
        employees = employees.filter(pk=employee.pk)
    employee_ids = list(employees.order_by("pk").select_for_update().values_list("pk", flat=True))
    if not employee_ids:
        raise ValueError("No hay funcionarios elegibles para el cargo y la delegación seleccionados.")
    existing = set(EmployeeGoalAssignment.objects.filter(
        period=period, employee_id__in=employee_ids,
    ).values_list("employee_id", flat=True))
    new_ids = [pk for pk in employee_ids if pk not in existing]
    EmployeeGoalAssignment.objects.bulk_create([
        EmployeeGoalAssignment(
            employee_id=pk, period=period, position=position, delegation=delegation,
            item_id=goal.item_id, weight=goal.weight, target_value=goal.target_value,
        )
        for pk in new_ids for goal in matrix
    ])
    return len(new_ids), len(existing)
