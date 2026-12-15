"""Vistas del shell (Parte 3: Inicio, cambio de delegación y placeholders)."""
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import Q
from django.shortcuts import redirect
from django.views import View
from django.views.generic import TemplateView

from operaciones.models import Attention
from operaciones.periodos import TUBO_ABIERTO, atenciones_ingresadas_en, tubos_del_periodo
from sgr_core.roles import ACTIONS

from . import access
from .access import ModulePermissionMixin
from .crud.attentions import attentions_scope
from .modules import MODULE_DESCRIPTIONS, MODULE_ICONS, MODULE_LABELS, MODULE_ORDER, MODULE_URL_NAMES
from .period_context import active_period, available_periods, operational_records

#: Etiquetas ES de las acciones (para "Puedes: ..." del Inicio).
ACTION_LABELS = dict(ACTIONS)

#: Alcance en minúsculas para el texto del Inicio.
SCOPE_TEXT = {
    "all": "todas las delegaciones",
    "authorized": "delegaciones autorizadas",
    "own_delegation": "su delegación",
    "own_records": "solo registros propios",
}


class HomeView(LoginRequiredMixin, TemplateView):
    """Inicio: 3 cifras + accesos del perfil (sin CRUD, Partes 4 a 7)."""

    template_name = "portal/home.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        user = self.request.user
        info = access.get_access(self.request)
        active = access.get_active_delegation(self.request)
        periodo = active_period(self.request)

        attentions = operational_records(self.request)["attentions"]
        if not info.can("attentions", "view"):
            attentions = attentions.none()
        ingresos = attentions_scope(self.request, Attention.alive.all()) if info.can("attentions", "view") else Attention.alive.none()
        registered = (ingresos.filter(atenciones_ingresadas_en(periodo)) if periodo else ingresos).count()
        in_progress = attentions.filter(status=Attention.AttentionStatus.IN_PROGRESS).count()

        resolved = attentions.filter(status=Attention.AttentionStatus.RESOLVED).count()

        cards = []
        for module in MODULE_ORDER:
            if not info.can(module, "view"):
                continue
            actions = [
                ACTION_LABELS.get(action, action)
                for module_key, action in sorted(info.permissions or [])
                if module_key == module
            ] if info.permissions is not None else [label for _, label in ACTIONS]
            cards.append({
                "key": module,
                "label": MODULE_LABELS[module],
                "description": MODULE_DESCRIPTIONS[module],
                "icon": MODULE_ICONS[module],
                "url_name": MODULE_URL_NAMES[module],
                "actions": ", ".join(actions).lower(),
            })
        hidden = [MODULE_LABELS[m] for m in MODULE_ORDER if not info.can(m, "view")]

        if active == access.ALL_DELEGATIONS:
            context_text = "Ves todas las delegaciones."
        elif active is not None:
            context_text = f"Delegación activa: {active.code} | Delegación {active.name}."
        else:
            context_text = ""

        full_name = user.get_full_name() or user.username
        from .dashboard import comparacion_delegaciones, kpis, ritmo_del_periodo

        ritmo = ritmo_del_periodo(self.request, periodo, comparar=True)
        scope = info.role.scope if info.role else ""
        comparison = []
        if ritmo and scope in ("all", "authorized") and info.can("achievements", "view"):
            comparison = comparacion_delegaciones(self.request, ritmo["filas"])
        commitments = None
        if periodo and scope == "own_records" and info.can("achievements", "view"):
            from .tubes_views import tubos_del_alcance

            records = tubos_del_alcance(self.request).filter(
                tubos_del_periodo(periodo),
                status__in=TUBO_ABIERTO,
            ).filter(Q(responsible__user=user) | Q(source_task__assigned_to__user=user))
            commitments = {"count": records.count(), "entries": list(records.order_by("due_date", "pk")[:5])}
        context.update({
            "ritmo": ritmo,
            "kpis": kpis(self.request, periodo),
            "dashboard_scope": scope,
            "dashboard_periods": available_periods(),
            "dashboard_comparison": comparison,
            "dashboard_commitments": commitments,
            "can_view_reports": info.can("reports", "view"),
            "can_view_achievements": info.can("achievements", "view"),
            "active_module": "home",
            "first_name": full_name.split()[0],
            "context_text": context_text,
            "scope_text": SCOPE_TEXT.get(scope, ""),
            "stat_registered": registered,
            "stat_in_progress": in_progress,
            "stat_third_label": "Atenciones resueltas",
            "stat_third_value": resolved,
            "stat_active_users": (
                access.visible_users(user).filter(is_active=True).count() if info.can("users", "view") else None
            ),
            "cards": cards,
            "hidden_labels": ", ".join(hidden),
        })
        return context


class SwitchDelegationView(LoginRequiredMixin, View):
    """Cambia la delegación activa solo por POST (validada en el servidor)."""

    def post(self, request):
        value = request.POST.get("delegation", "")
        if access.set_active_delegation(request, value):
            active = access.get_active_delegation(request)
            if active == access.ALL_DELEGATIONS:
                messages.success(request, "Delegación activa: todas las delegaciones.")
            elif active is not None:
                messages.success(
                    request,
                    f"Delegación activa: {active.code} | Delegación {active.name}.",
                )
        else:
            messages.error(request, "La delegación seleccionada no es válida para tu perfil.")
        return redirect("home")


class ModulePlaceholderView(LoginRequiredMixin, ModulePermissionMixin, TemplateView):
    """Página provisional 'Módulo en construcción' (ancla Partes 4 a 7)."""

    template_name = "portal/under_construction.html"
    module = None
    action = "view"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update({
            "active_module": self.module,
            "module_label": MODULE_LABELS.get(self.module, ""),
            "module_icon": MODULE_ICONS.get(self.module, "info"),
        })
        return context
