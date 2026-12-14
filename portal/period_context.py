"""Selección global de período y alcance temporal de los registros operativos."""

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import redirect
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views import View

from operaciones.calculos import periodo_vigente
from operaciones.models import Attention, PeriodTransfer, TubeEntry
from operaciones.periodos import atenciones_del_periodo, tubos_del_periodo, tubos_visibles_en
from sgr_core.models import Period

from . import access

SESSION_KEY = "active_period_id"
LEGACY_PARAMS = {"home": "periodo", "goals": "periodo", "achievements": "periodo", "reports": "period"}


def available_periods():
    return Period.alive.order_by("-start_date", "-pk")


def active_delegation_id(request):
    delegation = access.get_active_delegation(request)
    return getattr(delegation, "pk", None)


def requested_period(value):
    if value and len(str(value)) <= 19 and str(value).isascii() and str(value).isdigit():
        pk = int(value)
        if pk <= 2**63 - 1:
            return available_periods().filter(pk=pk).first()
    return None


def active_period(request):
    if not hasattr(request, "_sgr_period"):
        route = getattr(request, "resolver_match", None)
        parameter = LEGACY_PARAMS.get(route.url_name) if route else None
        selected = requested_period(request.GET.get(parameter)) if parameter else None
        if selected is not None:
            request.session[SESSION_KEY] = selected.pk
        request._sgr_period = (
            selected or requested_period(request.session.get(SESSION_KEY))
            or periodo_vigente(timezone.localdate())
        )
    return request._sgr_period


class SwitchPeriodView(LoginRequiredMixin, View):
    def post(self, request):
        period = requested_period(request.POST.get("period"))
        if period is None:
            messages.error(request, "El período seleccionado no está disponible.")
        else:
            request.session[SESSION_KEY] = period.pk
        target = request.POST.get("next", "")
        if target.startswith("/") and url_has_allowed_host_and_scheme(target, allowed_hosts=set()):
            return redirect(target)
        return redirect("home")


def _own_filters(period):
    return {
        "tasks": Q(tube_entry__in=TubeEntry.alive.filter(tubos_del_periodo(period))) | Q(
            tube_entry__isnull=True, goal__period=period,
        ),
        "attentions": atenciones_del_periodo(period),
        "tubes": tubos_del_periodo(period),
    }


def _operational_querysets(request):
    from .agenda_views import tareas_del_alcance
    from .crud.attentions import attentions_scope
    from .tubes_views import tubos_del_alcance

    return {
        "tasks": tareas_del_alcance(request).filter(goal__deleted_at__isnull=True),
        "attentions": attentions_scope(request, Attention.alive.all()),
        "tubes": tubos_del_alcance(request),
    }


def operational_records(request):
    """Registros visibles, antes de aplicar filtros de cada pantalla."""
    if hasattr(request, "_sgr_operational_records"):
        return request._sgr_operational_records

    scoped = _operational_querysets(request)
    period = active_period(request)
    if period is None:
        request._sgr_operational_records = scoped
        return scoped

    filters = _own_filters(period)
    records = {key: qs.filter(filters[key]) for key, qs in scoped.items()}
    records["tubes"] = scoped["tubes"].filter(tubos_visibles_en(period))
    if period.status != "Cerrado":
        older_unlinked = Q(tube_entry__isnull=True, goal__period__end_date__lt=period.start_date)
        current_or_open = Q(tube_entry__in=TubeEntry.alive.filter(tubos_visibles_en(period)))
        records["tasks"] = scoped["tasks"].filter(
            filters["tasks"] | ((current_or_open | older_unlinked) & ~Q(status="Completada")),
        )
    request._sgr_operational_records = records
    return records


def transfer_history(request, module, delegation_id=None):
    period = active_period(request)
    scoped = _operational_querysets(request)[module]
    lookup = {"tasks": "tube__source_task__in", "tubes": "tube__in", "attentions": "attention__in"}[module]
    history = PeriodTransfer.objects.filter(origin=period, **{lookup: scoped}).select_related("destination")
    if delegation_id:
        history = history.filter(delegation_id=delegation_id)
    if module == "tasks" and not access.can_access_letters(request.user):
        history = history.exclude(tube__channel=TubeEntry.Channel.LETTERS)
    return Paginator(history, 30).get_page(request.GET.get("historial"))
