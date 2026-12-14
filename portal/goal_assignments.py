"""Asignación individual o masiva de metas de evaluación."""

from django import forms
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect
from django.urls import reverse
from django.views.generic import FormView

from operaciones.metas import asignar_matriz, empleados_asignables
from sgr_core.models import Delegation, Period, Position

from . import access
from .audit import audit
from .modal import ModalFormMixin, is_modal
from .period_context import active_period


def can_assign_goals(request):
    info = access.get_access(request)
    return info.can("goals", "edit") and info.role.scope != "own_records"


class AssignmentForm(forms.Form):
    period = forms.ModelChoiceField(Period.alive.none(), label="Período")
    delegation = forms.ModelChoiceField(Delegation.alive.none(), label="Delegación")
    position = forms.ModelChoiceField(Position.alive.none(), label="Cargo")
    employee = forms.ModelChoiceField(empleados_asignables().none(), label="Funcionario", required=False)
    bulk = forms.BooleanField(label="Asignar a todos los funcionarios activos del cargo en la delegación", required=False)

    def __init__(self, *args, request, **kwargs):
        super().__init__(*args, **kwargs)
        delegations = access.allowed_delegations(request.user)
        self.fields["period"].queryset = Period.alive.filter(status="En curso").order_by("-start_date")
        self.fields["delegation"].queryset = Delegation.alive.filter(
            pk__in=[d.pk for d in delegations], status="Activa",
        ).order_by("name")
        self.fields["position"].queryset = Position.alive.filter(status="Activo", is_evaluated=True)
        self.fields["employee"].queryset = empleados_asignables().filter(
            delegation__in=self.fields["delegation"].queryset,
        ).select_related("user", "delegation").order_by("user__first_name", "user__last_name", "pk")
        for name, field in self.fields.items():
            if name != "bulk":
                field.widget.attrs.setdefault("class", "in")

    def clean(self):
        data = super().clean()
        employee = data.get("employee")
        if "employee" in data and bool(employee) == bool(data.get("bulk")):
            raise forms.ValidationError("Selecciona un funcionario o marca la asignación masiva.")
        if employee and (employee.position != data.get("position") or employee.delegation != data.get("delegation")):
            self.add_error("employee", "El funcionario debe pertenecer al cargo y a la delegación seleccionados.")
        return data


class GoalAssignmentView(ModalFormMixin, LoginRequiredMixin, access.ModulePermissionMixin, FormView):
    template_name = "portal/goal_assignment.html"
    form_class = AssignmentForm
    module = "goals"
    action = "edit"

    def get_form_kwargs(self):
        if not can_assign_goals(self.request):
            raise PermissionDenied
        return {**super().get_form_kwargs(), "request": self.request}

    def get_initial(self):
        delegations = access.allowed_delegations(self.request.user)
        key = self.request.GET.get("delegacion")
        delegation = next((d for d in delegations if str(d.pk) == key), access.get_active_delegation(self.request))
        initial = {"period": active_period(self.request), "delegation": getattr(delegation, "pk", None)}
        employee_id = self.request.GET.get("funcionario", "")
        if employee_id.isascii() and employee_id.isdigit() and len(employee_id) <= 18:
            employee = empleados_asignables().filter(
                pk=employee_id, delegation__in=delegations,
            ).only("delegation_id", "position_id").first()
            if employee:
                initial.update(employee=employee.pk, position=employee.position_id, delegation=employee.delegation_id)
        return initial

    def get_context_data(self, **kwargs):
        return super().get_context_data(active_module="goals", **kwargs)

    def form_valid(self, form):
        data = form.cleaned_data
        period, position, delegation = data["period"], data["position"], data["delegation"]
        try:
            created, unchanged = asignar_matriz(period, position, delegation, employee=data["employee"])
        except Period.DoesNotExist:
            form.add_error("period", "El período seleccionado ya no está disponible.")
            return self.form_invalid(form)
        except ValueError as error:
            form.add_error(None, str(error))
            return self.form_invalid(form)
        audit(self.request, "edit", module="goals", object_repr=f"{delegation.name} · {position.name}",
              detail=f"Período {period.name}. Funcionarios asignados: {created}. Ya asignados: {unchanged}.")
        messages.success(self.request, f"Funcionarios asignados: {created}. Ya asignados: {unchanged}.")
        destination = f"{reverse('goals')}?periodo={period.pk}"
        if is_modal(self.request):
            destination += f"&delegacion={delegation.pk}"
        return redirect(destination)
