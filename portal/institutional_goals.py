"""Mantenedor de metas institucionales e indicadores."""

from decimal import Decimal

from django import forms
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.forms import BaseInlineFormSet, inlineformset_factory
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.utils import timezone
from django.views.generic import TemplateView

from sgr_core.models import Delegation, InstitutionalGoal, MeasurementItem, Period

from . import access
from .audit import audit
from .modal import ModalFormMixin, is_modal
from .period_context import active_period


def scoped_goals(request):
    role = access.get_role(request.user)
    goals = InstitutionalGoal.objects.filter(period__deleted_at__isnull=True)
    if role is None or role.scope == "own_records":
        return goals.none()
    if role.scope == "all":
        return goals
    return goals.filter(delegation__in=access.allowed_delegations(request.user))


class GoalForm(forms.ModelForm):
    weight = forms.DecimalField(label="Ponderación (%)", min_value=0, max_value=100, decimal_places=2)

    class Meta:
        model = InstitutionalGoal
        fields = ("name", "description", "weight", "period", "delegation")
        widgets = {"description": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, request, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["period"].queryset = Period.alive.exclude(status="Cerrado").order_by("-start_date")
        role = access.get_role(request.user)
        delegations = Delegation.alive.filter(status="Activa")
        if role.scope != "all":
            delegations = delegations.filter(pk__in=[d.pk for d in access.allowed_delegations(request.user)])
        self.fields["delegation"].queryset = delegations
        for field in self.fields.values():
            field.widget.attrs.setdefault("class", "in")
        if self.instance.pk:
            for name in ("period", "delegation"):
                self.fields.pop(name)


class MeasurementForm(forms.ModelForm):
    target_value = forms.DecimalField(label="Valor objetivo", min_value=Decimal("0.01"), max_digits=10, decimal_places=2)

    class Meta:
        model = MeasurementItem
        fields = ("name", "unit_of_measure", "baseline", "target_value")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.setdefault("class", "in")


class MeasurementFormSet(BaseInlineFormSet):
    def delete_existing(self, obj, commit=True):
        if commit:
            obj.deleted_at = timezone.now()
            obj.save(update_fields=["deleted_at", "updated_at"])


Measurements = inlineformset_factory(
    InstitutionalGoal, MeasurementItem, form=MeasurementForm,
    formset=MeasurementFormSet, extra=3, can_delete_extra=False,
)


class InstitutionalGoalView(ModalFormMixin, LoginRequiredMixin, access.ModulePermissionMixin, TemplateView):
    template_name = "portal/institutional_goal.html"
    module = "goals"
    action = "view"
    operation = "detail"
    http_method_names = ["get", "post", "head", "options"]

    def get_context_data(self, **kwargs):
        info = access.get_access(self.request)
        return super().get_context_data(
            active_module="goals", can_edit_goal=info.can("goals", "edit"),
            can_disable_goal=info.can("goals", "delete"), **kwargs,
        )

    def _goal(self):
        if access.get_access(self.request).role.scope == "own_records":
            raise PermissionDenied
        if self.operation == "create":
            return InstitutionalGoal()
        return get_object_or_404(scoped_goals(self.request), pk=self.kwargs["pk"])

    def _forms(self, goal, data=None):
        initial = {"period": active_period(self.request)}
        if not goal.pk:
            key = self.request.GET.get("delegacion")
            initial["delegation"] = next((d for d in access.allowed_delegations(self.request.user) if str(d.pk) == key), None)
        form = GoalForm(data, instance=goal, request=self.request, initial=initial)
        items = Measurements(data, instance=goal, queryset=MeasurementItem.alive.all(), prefix="items")
        return form, items

    def get(self, request, *args, **kwargs):
        goal = self._goal()
        if self.operation == "disable":
            return self.http_method_not_allowed(request)
        if self.operation == "detail" or (goal.pk and (goal.deleted_at or goal.period.status == "Cerrado")):
            return self.render_to_response(self.get_context_data(
                goal=goal, measurements=goal.measurement_items.filter(deleted_at__isnull=True),
            ))
        form, items = self._forms(goal)
        return self.render_to_response(self.get_context_data(goal=goal, form=form, items=items))

    @transaction.atomic
    def post(self, request, *args, **kwargs):
        if self.operation == "detail":
            return self.http_method_not_allowed(request)
        goal = self._goal()
        if goal.pk:
            period = get_object_or_404(Period.alive.select_for_update(), pk=goal.period_id, status="En curso")
            goal = self._goal()
        if self.operation == "disable":
            if goal.tasks.filter(deleted_at__isnull=True).exists():
                messages.error(request, "La meta tiene tareas vinculadas. Debe permanecer activa para conservar su acceso.")
            elif goal.deleted_at is None:
                goal.deleted_at = timezone.now()
                goal.save(update_fields=["deleted_at", "updated_at"])
                audit(request, "delete", module=self.module, object_repr=goal.name)
                messages.success(request, "Meta desactivada.")
            return redirect("institutional_goal_detail", pk=goal.pk)

        form, items = self._forms(goal, request.POST)
        valid_goal, valid_items = form.is_valid(), items.is_valid()
        if valid_goal and valid_items:
            if not goal.pk:
                period = get_object_or_404(Period.alive.select_for_update(), pk=form.cleaned_data["period"].pk)
            if period.status == "Cerrado":
                form.add_error(None, "El período está cerrado.")
            elif goal.deleted_at:
                form.add_error(None, "La meta está desactivada.")
            else:
                goal = form.save()
                items.instance = goal
                items.save()
                audit(request, self.action, module=self.module, object_repr=goal.name)
                messages.success(request, "Meta guardada.")
                if self.operation == "create" and is_modal(request):
                    return redirect(f"{reverse('goals')}?periodo={goal.period_id}&delegacion={goal.delegation_id}")
                return redirect("institutional_goal_detail", pk=goal.pk)
        return self.render_to_response(self.get_context_data(goal=goal, form=form, items=items), status=400)
