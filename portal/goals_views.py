"""Metas por funcionario: asignación según cargo y trimestre (3.4)."""
from collections import defaultdict
from decimal import Decimal

from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import Prefetch
from django.views.generic import TemplateView

from operaciones.calculos import CODIGO_ITEM_TUBO, dias_habiles, dias_libres, factor_ajuste, meta_ajustada_item
from operaciones.metas import con_asignaciones, metas_del_funcionario
from operaciones.models import Employee, EmployeeDayOff
from operaciones.resultados_metas import cargar_resultado, cierre_de_metas, con_resultados_cerrados
from sgr_core.models import PositionItemGoal

from . import access
from .goal_assignments import can_assign_goals
from .institutional_goals import scoped_goals
from .period_context import active_period, available_periods
from .access import ModulePermissionMixin
from .modules import MODULE_ICONS, MODULE_LABELS


def funcionarios_del_alcance(request, period=None, *, comparar=False):
    """Funcionarios con cargo, dentro del alcance del usuario y la delegación activa."""
    role = access.get_role(request.user)
    active = access.get_active_delegation(request)
    snapshot = cierre_de_metas(period) if period else None
    qs = Employee.objects.select_related("user", "delegation", "position").prefetch_related(
        Prefetch("days_off", queryset=EmployeeDayOff.objects.filter(deleted_at__isnull=True)),
    )
    if role is None or active is None:
        return qs.none()
    delegation_ids = None if active == access.ALL_DELEGATIONS else [active.pk]
    if comparar and role.scope in ("all", "authorized"):
        delegation_ids = None if role.scope == "all" else [d.pk for d in access.allowed_delegations(request.user)]
    if snapshot:
        filters = {"goal_results__snapshot": snapshot}
        if delegation_ids is not None:
            filters["goal_results__delegation_id__in"] = delegation_ids
        qs = con_resultados_cerrados(qs.filter(**filters), snapshot)
    else:
        qs = qs.filter(deleted_at__isnull=True, user__is_active=True, position__isnull=False)
        if delegation_ids is not None:
            qs = qs.filter(delegation_id__in=delegation_ids)
    if role.scope == "own_records":
        qs = qs.filter(user_id=request.user.pk)
    return qs.order_by("position__code", "user__first_name", "user__last_name")


def _goal_row(employee, period, total_habiles, matrices, snapshot):
    if snapshot:
        record = employee.closed_goal_results[0]
        result = cargar_resultado(record)
        items = [
            {"nombre": item["item"].name, "peso": item["peso"], "meta": item["meta_base"],
             "ajustada": item["meta"], "es_tubo": item["es_tubo"]}
            for item in result["items"]
        ]
        delegation, position = record.delegation.name, record.position_name
        libres, asignado = result["libres"], result["asignado"]
    else:
        factor = factor_ajuste(employee, period)
        goals = metas_del_funcionario(employee, period, matrices=matrices, delegation_id=employee.delegation_id)
        items = [
            {"nombre": goal.item.name, "peso": goal.weight, "meta": goal.target_value,
             "ajustada": meta_ajustada_item(goal, factor), "es_tubo": goal.item.code == CODIGO_ITEM_TUBO}
            for goal in goals
        ]
        delegation, position = employee.delegation.name, employee.position_label
        libres = len(dias_libres(employee, period))
        asignado = any(g.delegation_id == employee.delegation_id for g in employee.period_goal_assignments)
    suma = sum((item["peso"] for item in items), Decimal("0"))
    for item in items:
        if item["es_tubo"]:
            for field in ("meta", "ajustada"):
                item[field] = f"{(item[field] * 100).normalize():f} %"
    return {
        "empleado": employee, "delegacion": delegation, "cargo": position, "libres": libres,
        "total_habiles": total_habiles, "items": items, "suma": suma, "suma_ok": suma == 100,
        "asignacion": asignado,
    }


class GoalsView(LoginRequiredMixin, ModulePermissionMixin, TemplateView):
    template_name = "portal/goals.html"
    module = "goals"
    action = "view"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        periodos = available_periods()
        periodo = active_period(self.request)

        metas = defaultdict(list)
        filas = []
        if periodo:
            snapshot = cierre_de_metas(periodo)
            goals = PositionItemGoal.objects.filter(
                period=periodo, deleted_at__isnull=True,
            ).select_related("item").order_by("item__code")
            for goal in goals:
                metas[goal.position_id].append(goal)

            total_habiles = len(dias_habiles(periodo.start_date, periodo.end_date))
            employees = funcionarios_del_alcance(self.request, periodo)
            if not snapshot:
                employees = con_asignaciones(employees, periodo)
            filas = [_goal_row(emp, periodo, total_habiles, metas, snapshot) for emp in employees]

        context.update({
            "active_module": "goals",
            "module_label": MODULE_LABELS["goals"],
            "module_icon": MODULE_ICONS["goals"],
            "periodos": periodos,
            "periodo": periodo,
            "filas": filas,
            "can_create_goal": access.get_access(self.request).can("goals", "create"),
            "can_assign_goal": can_assign_goals(self.request),
            "institutional_goals": scoped_goals(self.request).filter(period=periodo).select_related("delegation").order_by("name") if periodo else [],
            "sin_registros": not any(fila["items"] for fila in filas),
        })
        return context
