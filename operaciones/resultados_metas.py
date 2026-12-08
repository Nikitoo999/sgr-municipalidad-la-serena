"""Captura y lectura del resultado que quedó vigente al cerrar el trimestre."""

from datetime import date
from decimal import Decimal

from django.db.models import Prefetch, Q
from django.utils import timezone

from operaciones.metas import con_asignaciones, matrices_del_periodo
from operaciones.models import Employee, EmployeeGoalResult, GoalPeriodSnapshot
from sgr_core.models import ProjectItem


def cierre_de_metas(period):
    return getattr(period, "goal_snapshot", None) if period.status == "Cerrado" else None


def con_resultados_cerrados(employees, snapshot):
    return employees.prefetch_related(Prefetch(
        "goal_results", queryset=snapshot.results.select_related("delegation"), to_attr="closed_goal_results",
    ))


def resultado_cerrado(employee, snapshot):
    results = getattr(employee, "closed_goal_results", None)
    if results is not None:
        return next(iter(results), None)
    return snapshot.results.filter(employee=employee).select_related("delegation").first()


def cargar_resultado(result):
    """Reconstruye los decimales y datos de ítem del contrato del motor."""
    data = result.data
    numeric = ("puntaje_total", "suma_pesos", "porcentaje", "esperado", "bonus", "descuento")
    item_numeric = ("peso", "meta_base", "meta", "logrado", "razon", "puntaje")
    items = [
        {
            **row,
            "item": ProjectItem(**row["item"]),
            **{key: Decimal(row[key]) for key in item_numeric if row[key] is not None},
        }
        for row in data["items"]
    ]
    return {
        **data, **{key: Decimal(data[key]) for key in numeric}, "items": items,
        "registros": [(date.fromisoformat(day), item_id) for day, item_id in data["registros"]],
    }


def _serializar(result):
    numeric = ("puntaje_total", "suma_pesos", "porcentaje", "esperado", "bonus", "descuento")
    item_numeric = ("peso", "meta_base", "meta", "logrado", "razon", "puntaje")
    return {
        **result,
        **{key: str(result[key]) for key in numeric},
        "items": [
            {
                **row,
                "item": {"pk": row["item"].pk, "name": row["item"].name, "code": row["item"].code},
                **{key: str(row[key]) for key in item_numeric if row[key] is not None},
            }
            for row in result["items"]
        ],
        "registros": [(day.isoformat(), item_id) for day, item_id in result["registros"]],
    }


def capturar_resultados(period):
    """Se llama dentro del cierre, con el período bloqueado y aún en curso."""
    from operaciones.calculos import calcular_cumplimiento

    employees = Employee.objects.filter(
        Q(deleted_at__isnull=True, user__is_active=True, position__is_evaluated=True)
        | Q(goal_assignments__period=period),
    ).select_related("position").prefetch_related("days_off").distinct()
    rows = []
    matrices = matrices_del_periodo(period)
    corte = min(timezone.localdate(), period.end_date)
    snapshot, _ = GoalPeriodSnapshot.objects.update_or_create(period=period)
    for employee in con_asignaciones(employees, period):
        assignment = next(iter(employee.period_goal_assignments), None)
        delegation_id = assignment.delegation_id if assignment else employee.delegation_id
        result = calcular_cumplimiento(employee, period, corte, delegation_id=delegation_id, matrices=matrices)
        if result["items"]:
            rows.append(EmployeeGoalResult(
                snapshot=snapshot, employee=employee, delegation_id=delegation_id,
                position_name=assignment.position.name if assignment else employee.position_label,
                data=_serializar(result),
            ))
    snapshot.results.all().delete()
    EmployeeGoalResult.objects.bulk_create(rows)
