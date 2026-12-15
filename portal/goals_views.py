"""Metas por funcionario: asignación según cargo y trimestre (3.4)."""
from decimal import Decimal

from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.db.models import OuterRef, Prefetch, Q, Subquery
from django.views.generic import TemplateView

from operaciones.calculos import CODIGO_ITEM_TUBO, dias_habiles, dias_libres, factor_ajuste, meta_ajustada_item
from operaciones.metas import con_asignaciones, matrices_del_periodo, metas_del_funcionario
from operaciones.models import Employee, EmployeeDayOff, EmployeeGoalAssignment
from operaciones.resultados_metas import cargar_resultado, cierre_de_metas, con_resultados_cerrados

from . import access
from .search_filters import matching, normalize
from .goal_assignments import can_assign_goals
from .institutional_goals import scoped_goals
from .period_context import active_period, available_periods
from .access import ModulePermissionMixin
from .modules import MODULE_ICONS, MODULE_LABELS


def funcionarios_del_alcance(request, period=None, *, comparar=False, delegation=None):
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
    if delegation is not None:
        delegation_ids = [delegation.pk]
    if period and role.scope == "own_records":
        delegation_ids = None
    if snapshot:
        filters = {"goal_results__snapshot": snapshot}
        if delegation_ids is not None:
            filters["goal_results__delegation_id__in"] = delegation_ids
        qs = con_resultados_cerrados(qs.filter(**filters), snapshot)
    else:
        qs = qs.filter(deleted_at__isnull=True, user__is_active=True)
        if period:
            assigned = EmployeeGoalAssignment.alive.filter(period=period, employee_id=OuterRef("pk"))
            qs = qs.annotate(assigned_delegation=Subquery(assigned.order_by("pk").values("delegation_id")[:1]))
            qs = qs.filter(Q(position__isnull=False) | Q(assigned_delegation__isnull=False))
            if delegation_ids is not None:
                qs = qs.filter(
                    Q(assigned_delegation__in=delegation_ids)
                    | Q(assigned_delegation__isnull=True, delegation_id__in=delegation_ids)
                )
        else:
            qs = qs.filter(position__isnull=False)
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
        evaluable = True
        asignable = False
    else:
        factor = factor_ajuste(employee, period)
        goals = metas_del_funcionario(employee, period, matrices=matrices)
        items = [
            {"nombre": goal.item.name, "peso": goal.weight, "meta": goal.target_value,
             "ajustada": meta_ajustada_item(goal, factor), "es_tubo": goal.item.code == CODIGO_ITEM_TUBO}
            for goal in goals
        ]
        assignment = next(iter(employee.period_goal_assignments), None)
        delegation = assignment.delegation.name if assignment else employee.delegation.name
        position = assignment.position.name if assignment else employee.position_label
        libres = len(dias_libres(employee, period))
        asignado = assignment is not None
        position_config = assignment.position if assignment else employee.position
        evaluable = bool(position_config and position_config.is_evaluated)
        asignable = bool(
            not asignado and items and evaluable and position_config.status == "Activo"
            and position_config.deleted_at is None and employee.delegation.status == "Activa"
            and employee.delegation.deleted_at is None
        )
    suma = sum((item["peso"] for item in items), Decimal("0"))
    for item in items:
        if item["es_tubo"]:
            for field in ("meta", "ajustada"):
                item[field] = f"{(item[field] * 100).normalize():f} %"
    return {
        "empleado": employee, "delegacion": delegation, "cargo": position, "libres": libres,
        "total_habiles": total_habiles, "items": items, "suma": suma, "suma_ok": suma == 100,
        "asignacion": asignado, "evaluable": evaluable, "asignable": asignable,
    }


class GoalsView(LoginRequiredMixin, ModulePermissionMixin, TemplateView):
    template_name = "portal/goals.html"
    module = "goals"
    action = "view"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        info = access.get_access(self.request)
        periodos = available_periods()
        periodo = active_period(self.request)
        delegations = access.allowed_delegations(self.request.user)
        choice = self.request.GET.get("delegacion")
        if choice is None:
            active = access.get_active_delegation(self.request)
            selected = next((d for d in delegations if d == active), None)
        elif choice == "todas" and info.role.scope in ("all", "authorized"):
            selected = None
        else:
            selected = next((d for d in delegations if str(d.pk) == choice), None)
            if selected is None:
                raise PermissionDenied

        query = self.request.GET.get("q", "").strip()[:100]
        goals = scoped_goals(self.request).filter(period=periodo).select_related("delegation", "period")
        if selected:
            goals = goals.filter(delegation=selected)
        filas = []
        if periodo:
            snapshot = cierre_de_metas(periodo)
            metas = None if snapshot else matrices_del_periodo(periodo)
            total_habiles = len(dias_habiles(periodo.start_date, periodo.end_date))
            employees = funcionarios_del_alcance(
                self.request, periodo, comparar=selected is None, delegation=selected,
            )
            if not snapshot:
                employees = con_asignaciones(employees, periodo)
            filas = [_goal_row(emp, periodo, total_habiles, metas, snapshot) for emp in employees]

        if query:
            goals = matching(goals, query, "META", "name", "delegation__name")
            words = normalize(query).split()

            def matches(row):
                text = normalize(f"{row['empleado']} {row['delegacion']} {row['cargo']}")
                return all(word in text for word in words)

            filas = [row for row in filas if matches(row)]
        context.update({
            "query": query,
            "active_module": "goals",
            "module_label": MODULE_LABELS["goals"],
            "module_icon": MODULE_ICONS["goals"],
            "periodos": periodos,
            "periodo": periodo,
            "filas": filas,
            "can_create_goal": info.can("goals", "create") and info.role.scope != "own_records",
            "can_assign_goal": bool(periodo and periodo.status == "En curso" and can_assign_goals(self.request)),
            "can_edit_goal": info.can("goals", "edit"),
            "can_disable_goal": info.can("goals", "delete"),
            "institutional_goals": goals.order_by("name", "pk"),
            "filter_delegations": delegations if info.role.scope in ("all", "authorized") else [],
            "selected_delegation": selected,
            "show_institutional_goals": info.role.scope != "own_records",
        })
        return context
