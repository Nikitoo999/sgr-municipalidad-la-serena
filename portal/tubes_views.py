"""Tubo de trabajo por delegación y gestión privada de cartas.

Unidad 3 (formato Card / modelo Canvas): la vista por defecto es un tablero de
cuatro columnas (Ingresados, Pendientes, En proceso, Realizados) con cuatro
indicadores arriba; la planilla (tabla paginada) sigue disponible.

Agenda colectiva según la Guía (RF-016 a RF-021):

- Cada cambio queda en el historial (``TubeStatusChange``): estado anterior y
  nuevo, autor, fecha y observación (RF-018).
- Plazos (RF-019): vencidos y próximos a vencer destacados; los realizados
  después de la fecha comprometida se marcan "fuera de plazo". Reprogramar
  exige motivo ("informar al usuario cuando no podemos cumplir en fecha").
- Reasignación con motivo (HU-15) y comentarios por solicitud (RF-035).
- Resumen colectivo por funcionario y delegación con la exigencia del 80 %
  (RF-021, diapositiva 14 de la presentación de la matriz).
"""
from collections import Counter, defaultdict
from datetime import timedelta
from urllib.parse import urlencode

from django import forms
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.paginator import Paginator
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Count, Exists, F, OuterRef, Q, Case, IntegerField, Value, When
from operaciones.models import Task, Activity, Evidence
from django.db import transaction
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views import View
from django.views.generic import TemplateView

from operaciones import rules
from operaciones.periodos import tubos_visibles_en
from operaciones.models import Employee, RecordComment, TubeEntry, TubeStatusChange
from operaciones.tareas_tubos import asignar_seguimiento_en_tubo
from sgr_core.models import CommunityOrganization, Delegation, InstitutionalGoal

from . import access
from .period_context import active_period, operational_records, transfer_history
from .access import ModulePermissionMixin
from .audit import audit
from .modal import ModalFormMixin
from .modules import MODULE_ICONS, MODULE_LABELS

POR_PAGINA = 25
#: Tarjetas por columna en el tablero (el resto se consulta en la planilla).
POR_COLUMNA = 60
#: Días antes del compromiso en que una solicitud se marca "próxima a vencer".
DIAS_PROXIMO_A_VENCER = 3
#: Porcentaje de solicitudes realizadas que exige la matriz (diapositiva 14).
UMBRAL_TUBO = 80
#: "Realizado" solo se alcanza cerrando con foto y código de verificación.
ESTADOS_EDITABLES = [
    (valor, etiqueta) for valor, etiqueta in TubeEntry.Status.choices
    if valor != TubeEntry.Status.DONE
]
ABIERTOS = (TubeEntry.Status.RECEIVED, TubeEntry.Status.PENDING, TubeEntry.Status.IN_PROGRESS)
#: Columnas del tablero, en orden: (estado, título, clase de color).
COLUMNAS_TABLERO = (
    (TubeEntry.Status.RECEIVED, "1. Ingresados", "col-received"),
    (TubeEntry.Status.PENDING, "2. Pendientes", "col-pending"),
    (TubeEntry.Status.IN_PROGRESS, "3. En proceso", "col-progress"),
    (TubeEntry.Status.DONE, "4. Realizados", "col-done"),
)
#: Siguiente paso sugerido en cada tarjeta (botón rápido).
SIGUIENTE_ESTADO = {
    TubeEntry.Status.RECEIVED: (TubeEntry.Status.PENDING, "A Pendiente"),
    TubeEntry.Status.PENDING: (TubeEntry.Status.IN_PROGRESS, "A Proceso"),
    TubeEntry.Status.IN_PROGRESS: (TubeEntry.Status.DONE, "Realizar"),
}
VISTAS = ("tablero", "planilla")
#: Largo mínimo del motivo al reprogramar o reasignar.
MOTIVO_MIN = 5


def tube_delegations(user):
    return [
        delegation for delegation in access.allowed_delegations(user)
        if delegation.status == "Activa" and delegation.deleted_at is None
    ]


def selected_tube_delegation(request, delegations):
    value = request.GET.get("delegacion", "")
    if not value:
        return ""
    if value not in {str(delegation.pk) for delegation in delegations}:
        raise PermissionDenied
    return value


def tubos_del_alcance(request):
    return TubeEntry.alive.filter(
        source_task__deleted_at__isnull=True,
        delegation_id__in=[d.pk for d in tube_delegations(request.user)],
    ).exclude(channel=TubeEntry.Channel.LETTERS).filter(
        Q(source_task__isnull=True) | Q(source_task__goal__delegation_id=F("delegation_id")),
    )


def letters_tubos_del_alcance(request):
    if not access.can_access_letters(request.user):
        return TubeEntry.alive.none()
    return TubeEntry.alive.filter(
        channel=TubeEntry.Channel.LETTERS,
        source_task__deleted_at__isnull=True,
        delegation_id__in=[d.pk for d in tube_delegations(request.user)],
    )


def tube_scope_for_request(request, entry_id):
    entry = TubeEntry.alive.filter(pk=entry_id).only("channel").first()
    if entry is None:
        return TubeEntry.alive.none()
    if entry.channel == TubeEntry.Channel.LETTERS:
        return letters_tubos_del_alcance(request)
    return tubos_del_alcance(request)


def _pct(parte, total):
    return round(parte * 100 / total, 1) if total else None


def indicadores(conteo):
    """Las cuatro tarjetas de resumen del tablero."""
    validos = sum(n for st, n in conteo.items() if st != TubeEntry.Status.NOT_APPLICABLE)
    realizados = conteo.get(TubeEntry.Status.DONE, 0)
    tasa = _pct(realizados, validos)
    return [
        {"clave": "total", "titulo": "Gestiones en tubo", "valor": validos,
         "detalle": "Derivadas para seguimiento", "css": "k-total"},
        {"clave": "done", "titulo": "Realizadas / concluidas", "valor": realizados,
         "detalle": f"Tasa de resolución: {str(tasa).replace('.', ',')} %" if tasa is not None
         else "Tasa de resolución: —", "css": "k-done"},
        {"clave": "in_progress", "titulo": "En proceso activo", "valor": conteo.get(TubeEntry.Status.IN_PROGRESS, 0),
         "detalle": "Con cuadrilla o área de apoyo", "css": "k-progress"},
        {"clave": "pending", "titulo": "Pendientes / alerta", "valor": conteo.get(TubeEntry.Status.PENDING, 0),
         "detalle": "Esperando gestión técnica", "css": "k-alert"},
    ]


def marcar_plazos(entrada, hoy):
    """Marca vencida / próxima a vencer / fuera de plazo (RF-019)."""
    abierta = entrada.status in ABIERTOS
    due = entrada.due_date
    entrada.vencida = bool(due and abierta and due < hoy)
    entrada.proxima = bool(due and abierta and hoy <= due <= hoy + timedelta(days=DIAS_PROXIMO_A_VENCER))
    entrada.fuera_de_plazo = bool(
        due and entrada.status == TubeEntry.Status.DONE and entrada.completed_at
        and timezone.localtime(entrada.completed_at).date() > due
    )
    return entrada


def resumen_por_funcionario(qs, hoy):
    """% realizado por funcionario y total de la delegación (RF-021).

    No cuentan las solicitudes "No aplica". Se compara con la exigencia del
    80 % de la matriz.
    """
    filas = defaultdict(lambda: {"total": 0, "realizadas": 0, "abiertas": 0, "vencidas": 0})
    datos = qs.exclude(status=TubeEntry.Status.NOT_APPLICABLE).values_list(
        "status", "due_date", "responsible_id",
        "responsible__user__first_name", "responsible__user__last_name", "responsible__user__username",
    )
    for status, due, resp_id, nombre, apellido, username in datos:
        fila = filas[resp_id or 0]
        fila["nombre"] = (f"{nombre} {apellido}".strip() or username) if resp_id else "Sin asignar"
        fila["total"] += 1
        if status == TubeEntry.Status.DONE:
            fila["realizadas"] += 1
        else:
            fila["abiertas"] += 1
            if due and due < hoy:
                fila["vencidas"] += 1
    lista = sorted(filas.values(), key=lambda f: f["nombre"])
    total = {"nombre": "Total delegación", "total": 0, "realizadas": 0, "abiertas": 0, "vencidas": 0}
    for fila in lista:
        for clave in ("total", "realizadas", "abiertas", "vencidas"):
            total[clave] += fila[clave]
    for fila in lista + [total]:
        fila["pct"] = _pct(fila["realizadas"], fila["total"])
        fila["cumple"] = fila["pct"] is not None and fila["pct"] >= UMBRAL_TUBO
    return lista, total


def registrar_cambio(entrada, kind, user, de="", a="", notas=""):
    """Agrega una fila al historial de la solicitud (RF-018)."""
    return TubeStatusChange.objects.create(
        entry=entrada, kind=kind, from_value=str(de or "")[:80], to_value=str(a or "")[:80],
        notes=(notas or "").strip(), changed_by=user if getattr(user, "is_authenticated", False) else None,
    )


class LetterTubeListView(LoginRequiredMixin, ModulePermissionMixin, TemplateView):
    template_name = "portal/letters.html"
    module = "achievements"
    action = "view"

    def dispatch(self, request, *args, **kwargs):
        if not access.can_access_letters(request.user):
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        delegations = tube_delegations(self.request.user)
        selected = selected_tube_delegation(self.request, delegations)
        qs = letters_tubos_del_alcance(self.request)
        period = active_period(self.request)
        if period:
            qs = qs.filter(tubos_visibles_en(period))
        if selected:
            qs = qs.filter(delegation_id=selected)
        estado = self.request.GET.get("estado", "")
        if estado in dict(TubeEntry.Status.choices):
            qs = qs.filter(status=estado)
        busca = self.request.GET.get("q", "").strip()
        if busca:
            qs = qs.filter(
                Q(title__icontains=busca)
                | Q(requester__icontains=busca)
                | Q(letter_number__icontains=busca)
                | Q(responsible__user__first_name__icontains=busca)
                | Q(responsible__user__last_name__icontains=busca)
            )
        hoy = timezone.localdate()
        qs = qs.select_related(
            "delegation",
            "responsible__user",
            "organization",
            "source_task__goal__period",
            "intake_period",
            "carried_to_period",
        ).annotate(
            _overdue=Case(
                When(status__in=ABIERTOS, due_date__lt=hoy, then=Value(0)),
                When(priority=True, then=Value(1)),
                default=Value(2),
                output_field=IntegerField(),
            ),
        ).order_by("_overdue", "due_date", "-priority", "request_date", "pk")
        entries = Paginator(qs, POR_PAGINA).get_page(self.request.GET.get("page"))
        for entry in entries:
            marcar_plazos(entry, hoy)
        context.update({
            "active_module": "achievements",
            "module_label": "Tubo de cartas",
            "entries": entries,
            "estado": estado,
            "estados": TubeEntry.Status.choices,
            "q": busca,
            "hoy": hoy,
            "letter_delegations": delegations,
            "filter_delegations": delegations,
            "selected_delegation": selected,
            "querystring": urlencode({"q": busca, "estado": estado, "delegacion": selected}),
            "letter_responsibles": Employee.objects.filter(
                deleted_at__isnull=True,
                user__is_active=True,
                delegation_id__in=[d.pk for d in access.allowed_delegations(self.request.user)],
            ).select_related("user", "delegation").order_by("delegation__name", "user__first_name"),
        })
        return context


class LetterTubeCreateView(LoginRequiredMixin, ModulePermissionMixin, View):
    module = "achievements"
    action = "create"

    def dispatch(self, request, *args, **kwargs):
        if not access.can_access_letters(request.user):
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)

    def post(self, request):
        data = request.POST.copy()
        data["origin"] = TubeEntry.Origin.EXTERNAL
        form = TubeEntryForm(data, request.FILES, delegations=access.allowed_delegations(request.user))
        if form.is_valid():
            from operaciones.calculos import periodo_vigente

            entry = form.save(commit=False)
            entry.channel = TubeEntry.Channel.LETTERS
            entry.intake_period = periodo_vigente(timezone.localdate(), lock=True)
            entry.save()
            registrar_cambio(
                entry,
                TubeStatusChange.Kind.CREATED,
                request.user,
                a=entry.get_status_display(),
                notas="Carta registrada.",
            )
            messages.success(request, f"Carta {entry.code} registrada.")
        else:
            messages.error(request, f"No se pudo registrar la carta: {_errores(form)}")
        return redirect("letters_tube")


class TubeListView(LoginRequiredMixin, ModulePermissionMixin, TemplateView):
    template_name = "portal/tubes.html"
    module = "achievements"
    action = "view"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        info = access.get_access(self.request)
        filter_delegations = tube_delegations(self.request.user)
        selected = selected_tube_delegation(self.request, filter_delegations)
        estado = self.request.GET.get("estado", "")
        prio = self.request.GET.get("prio", "")
        vista = self.request.GET.get("vista", "")
        if vista not in VISTAS:
            vista = VISTAS[0]

        context["transfer_history"] = transfer_history(self.request, "tubes", delegation_id=selected)
        base = operational_records(self.request)["tubes"]
        if selected:
            base = base.filter(delegation_id=selected)
        if prio == "1":
            base = base.filter(priority=True)
        else:
            prio = ""

        from .search_filters import matching

        query = self.request.GET.get("q", "").strip()[:100]
        staff = list(base.exclude(responsible=None).order_by("responsible__user__first_name").values_list(
            "responsible_id", "responsible__user__first_name", "responsible__user__last_name",
            "responsible__user__username").distinct())
        choices = [(str(pk), f"{first} {last}".strip() or username) for pk, first, last, username in staff]
        person = self.request.GET.get("responsable", "")
        if person in dict(choices):
            base = base.filter(responsible_id=person)
        else:
            person = ""
        base = matching(base, query, "TUB", "title", "requester", "delegation__name",
                        "responsible__user__first_name", "responsible__user__last_name")
        if estado in TubeEntry.Status.values:
            base = base.filter(status=estado)
        else:
            estado = ""
        conteo = Counter(base.values_list("status", flat=True))
        validos = sum(n for st, n in conteo.items() if st != TubeEntry.Status.NOT_APPLICABLE)
        realizados = conteo.get(TubeEntry.Status.DONE, 0)
        porcentaje = _pct(realizados, validos)
        resumen = [(etiqueta, conteo.get(valor, 0)) for valor, etiqueta in TubeEntry.Status.choices]

        qs = base
        hoy = timezone.localdate()
        live = Q(source_task__activities__deleted_at__isnull=True)
        approved = live & Q(source_task__activities__evidences__is_validated=True,
                            source_task__activities__evidences__deleted_at__isnull=True)
        qs = qs.select_related("delegation", "responsible__user", "organization", "intake_period",
                               "source_task__goal__period").annotate(
            total_activities=Count("source_task__activities", filter=live, distinct=True),
            approved_activities=Count("source_task__activities", filter=approved, distinct=True),
            _overdue=Case(
                When(status__in=ABIERTOS, due_date__lt=hoy, then=Value(0)),
                When(priority=True, then=Value(1)),
                default=Value(2),
                output_field=IntegerField(),
            ),
        ).order_by("_overdue", "due_date", "-priority", "-request_date", "pk")

        columnas, pagina = [], None
        if vista == "tablero":
            for valor, titulo, css in COLUMNAS_TABLERO:
                orden = (
                    ("-completed_at", "-pk")
                    if valor == TubeEntry.Status.DONE
                    else ("_overdue", "due_date", "-priority", "request_date", "pk")
                )
                tarjetas = list(qs.filter(status=valor).order_by(*orden)[:POR_COLUMNA])
                for tarjeta in tarjetas:
                    tarjeta.siguiente = SIGUIENTE_ESTADO.get(tarjeta.status)
                    marcar_plazos(tarjeta, hoy)
                columnas.append({
                    "estado": valor, "titulo": titulo, "css": css,
                    "tarjetas": tarjetas, "total": conteo.get(valor, 0),
                })
        else:
            pagina = Paginator(qs, POR_PAGINA).get_page(self.request.GET.get("page"))
            for entrada in pagina:
                marcar_plazos(entrada, hoy)
        filas_resumen, total_resumen = resumen_por_funcionario(base, hoy)

        active = access.get_active_delegation(self.request)
        delegaciones, responsables = [], []
        if info.can("achievements", "create"):
            delegaciones = filter_delegations
            responsables = Employee.objects.filter(
                deleted_at__isnull=True, user__is_active=True,
                delegation_id__in=[d.pk for d in delegaciones],
            ).select_related("user", "delegation").order_by("delegation__name", "user__first_name")

        filtros = {k: v for k, v in (("delegacion", selected), ("estado", estado), ("prio", prio), ("q", query), ("responsable", person)) if v}
        context.update({
            "active_module": "achievements",
            "module_label": MODULE_LABELS["achievements"],
            "module_icon": MODULE_ICONS["achievements"],
            "vista": vista,
            "columnas": columnas, "q": query, "people": choices, "person": person,
            "indicadores": indicadores(conteo),
            "sin_registros": not conteo or (estado and not conteo.get(estado)),
            "no_aplica": conteo.get(TubeEntry.Status.NOT_APPLICABLE, 0),
            "pagina": pagina,
            "selected_delegation": selected,
            "filter_delegations": filter_delegations,
            "estado": estado,
            "prio": prio,
            "estados": TubeEntry.Status.choices,
            "estados_editables": ESTADOS_EDITABLES,
            "resumen": resumen,
            "porcentaje": porcentaje,
            "filas_resumen": filas_resumen,
            "total_resumen": total_resumen,
            "umbral_tubo": UMBRAL_TUBO,
            "querystring": urlencode({**filtros, "vista": vista}),
            "url_tablero": "?" + urlencode({**filtros, "vista": "tablero"}),
            "url_planilla": "?" + urlencode({**filtros, "vista": "planilla"}),
            "volver": self.request.get_full_path(),
            "can_create": info.can("achievements", "create"),
            "can_edit": info.can("achievements", "edit"),
            "delegaciones": delegaciones,
            "responsables": responsables,
            "activa_pk": active.pk if active not in (None, access.ALL_DELEGATIONS) else None,
            "hoy": hoy.isoformat(),
        })
        return context


class TubeEntryForm(forms.ModelForm):
    class Meta:
        model = TubeEntry
        fields = [
            "delegation", "title", "origin", "requester", "territory", "responsible",
            "request_date", "due_date", "support_area", "notes", "letter_number", "contact_phone",
            "organization",
        ]

    def __init__(self, *args, delegations=(), **kwargs):
        super().__init__(*args, **kwargs)
        pks = [d.pk for d in delegations]
        self.fields["delegation"].queryset = Delegation.objects.filter(pk__in=pks)
        self.fields["responsible"].queryset = Employee.objects.filter(
            deleted_at__isnull=True, user__is_active=True, delegation_id__in=pks,
        )
        self.fields["organization"].queryset = CommunityOrganization.alive.all()
        self.fields["organization"].required = False

    def clean_request_date(self):
        """Nuevo requerimiento, punto 4: la semana se completa hasta el lunes siguiente."""
        fecha = self.cleaned_data.get("request_date")
        error = rules.past_week_entry_error(fecha)
        if error:
            raise forms.ValidationError(error)
        if fecha and fecha > timezone.localdate():
            raise forms.ValidationError("La fecha de solicitud no puede ser futura.")
        return fecha

    def clean(self):
        cleaned = super().clean()
        delegacion, responsable = cleaned.get("delegation"), cleaned.get("responsible")
        if delegacion and responsable and responsable.delegation_id != delegacion.pk:
            self.add_error("responsible", "El responsable debe pertenecer a la delegación elegida.")
        organizacion = cleaned.get("organization")
        if (delegacion and organizacion and organizacion.delegation_id
                and organizacion.delegation_id != delegacion.pk):
            self.add_error("organization", "La organización pertenece a otra delegación.")
        solicitud, compromiso = cleaned.get("request_date"), cleaned.get("due_date")
        if solicitud and compromiso and compromiso < solicitud:
            self.add_error("due_date", "La fecha de compromiso no puede ser anterior a la solicitud.")
        return cleaned


class TubeCloseForm(forms.ModelForm):
    code = forms.CharField(max_length=8)

    class Meta:
        model = TubeEntry
        fields = ["proof_image"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["proof_image"].required = True

    def clean_code(self):
        ingresado = self.cleaned_data["code"].strip().upper()
        if ingresado != self.instance.verification_code:
            raise forms.ValidationError("El código no coincide con el de la solicitud.")
        return ingresado


def _errores(form):
    return "; ".join(e for lista in form.errors.values() for e in lista)


def _volver(request):
    """Vuelve al tablero, planilla o detalle de origen (con sus filtros) si es seguro."""
    destino = request.POST.get("next", "")
    if destino and url_has_allowed_host_and_scheme(
        destino, allowed_hosts={request.get_host()}, require_https=request.is_secure(),
    ) and destino.startswith(reverse("tubes")):
        return redirect(destino)
    return redirect("tubes")


def _es_ajax(request):
    return request.headers.get("x-requested-with") == "XMLHttpRequest"


def _nombre(employee):
    return employee.full_name if employee is not None else "Sin asignar"


class TubeCreateView(LoginRequiredMixin, ModulePermissionMixin, View):
    """Ingresa una solicitud al tubo."""

    module = "achievements"
    action = "create"

    def post(self, request):
        form = TubeEntryForm(request.POST, delegations=tube_delegations(request.user))
        if form.is_valid():
            from operaciones.calculos import periodo_vigente

            with transaction.atomic():
                entrada = form.save(commit=False)
                hoy = timezone.localdate()
                vigente = periodo_vigente(hoy, lock=True)
                if vigente and vigente.activated_at and vigente.start_date > hoy:
                    entrada.intake_period = vigente
                entrada.save()
            registrar_cambio(entrada, TubeStatusChange.Kind.CREATED, request.user,
                             a=entrada.get_status_display(), notas=entrada.notes)
            audit(request, "create", module="achievements",
                object_repr=f"Tubo {entrada.code}", detail=f"Ingresada por {request.user}")
            aviso = "" if entrada.has_contact else (
                " Sin teléfono del solicitante la solicitud no suma puntaje: agrégalo apenas lo tengas."
            )
            messages.success(
                request,
                f"Solicitud {entrada.code} ingresada. Código de verificación: {entrada.verification_code}.{aviso}",
            )
        else:
            messages.error(request, f"No se pudo ingresar la solicitud: {_errores(form)}")
        return _volver(request)


def locked_tube(queryset, pk):
    entry = get_object_or_404(queryset, pk=pk)
    if entry.source_task_id:
        Task.alive.select_for_update().get(pk=entry.source_task_id)
    return get_object_or_404(queryset.select_for_update(), pk=pk)


def task_activities(task_id):
    approved = Evidence.alive.filter(activity_id=OuterRef("pk"), is_validated=True)
    return Activity.alive.filter(task_id=task_id).annotate(approved=Exists(approved)).order_by("pk")


class TubeFollowUpForm(forms.Form):
    title = forms.CharField(label="Título de la tarea", max_length=100)
    description = forms.CharField(label="Instrucciones para el funcionario", required=False,
                                  widget=forms.Textarea(attrs={"rows": 2}))
    goal = forms.ModelChoiceField(label="Meta trimestral", queryset=InstitutionalGoal.alive.none())
    assigned_to = forms.ModelChoiceField(label="Funcionario", queryset=Employee.alive.none())
    due_date = forms.DateField(label="Fecha de compromiso", widget=forms.DateInput(attrs={"type": "date"}))

    def __init__(self, *args, entry, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["goal"].queryset = InstitutionalGoal.alive.filter(
            delegation_id=entry.delegation_id, period__deleted_at__isnull=True, period__status="En curso",
        ).select_related("period").order_by("period__start_date", "name")
        self.fields["assigned_to"].queryset = Employee.alive.filter(
            delegation_id=entry.delegation_id, user__is_active=True,
        ).select_related("user").order_by("user__first_name", "user__last_name")
        self.fields["assigned_to"].initial = entry.responsible_id
        self.fields["due_date"].initial = entry.due_date
        for field in self.fields.values():
            field.widget.attrs["class"] = "in"

    def clean_due_date(self):
        due = self.cleaned_data["due_date"]
        if due < timezone.localdate():
            raise ValidationError("El plazo de la nueva tarea debe ser desde hoy.")
        return due


class TubeFollowUpView(LoginRequiredMixin, ModulePermissionMixin, View):
    module = "achievements"
    action = "edit"

    @transaction.atomic
    def post(self, request, entry_id):
        if not access.can_assign_tasks(request):
            raise PermissionDenied
        entry = locked_tube(tube_scope_for_request(request, entry_id), entry_id)
        if entry.source_task_id or entry.status not in ABIERTOS:
            messages.error(request, "La gestión ya tiene seguimiento o está cerrada.")
            return redirect("tube_detail", entry_id=entry.pk)
        form = TubeFollowUpForm(request.POST, entry=entry)
        if not form.is_valid():
            messages.error(request, _errores(form))
            return redirect("tube_detail", entry_id=entry.pk)
        task = asignar_seguimiento_en_tubo(entry, Task(status="Pendiente", **form.cleaned_data), request.user)
        messages.success(request, f"Tarea {task.code} asignada a {task.assigned_to.full_name}.")
        return redirect("tube_detail", entry_id=entry.pk)


class TubeDetailView(ModalFormMixin, LoginRequiredMixin, ModulePermissionMixin, TemplateView):
    """Ficha de una solicitud: datos, historial, acciones y comentarios.

    Se abre como ventana emergente desde el tablero ("Ver") o como página.
    """

    template_name = "portal/tube_detail.html"
    module = "achievements"
    action = "view"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        entrada = get_object_or_404(
            tube_scope_for_request(self.request, self.kwargs["entry_id"]).select_related(
                "delegation", "responsible__user", "organization", "carried_to_period",
                "intake_period", "source_task__goal__period", "source_task__assigned_to",
            ),
            pk=self.kwargs["entry_id"],
        )
        hoy = timezone.localdate()
        marcar_plazos(entrada, hoy)
        info = access.get_access(self.request)
        responsables = Employee.objects.filter(
            deleted_at__isnull=True, user__is_active=True, delegation_id=entrada.delegation_id,
        ).select_related("user").order_by("user__first_name", "user__last_name")
        employee = getattr(self.request.user, "employee", None)
        can_see_activities = (
            info.role.scope != "own_records"
            or (entrada.source_task and employee and entrada.source_task.assigned_to_id == employee.pk)
        )
        activities = list(task_activities(entrada.source_task_id).prefetch_related("evidences")) if (
            entrada.source_task_id and can_see_activities
        ) else []
        if (not entrada.source_task_id and entrada.status in ABIERTOS
                and info.can("achievements", "edit") and access.can_assign_tasks(self.request)):
            context["follow_up_form"] = TubeFollowUpForm(entry=entrada)
        context.update({
            "activities": activities, "approved_count": sum(activity.approved for activity in activities),
            "can_review": access.can_review_activities(self.request.user),
            "active_module": "achievements",
            "module_label": MODULE_LABELS["achievements"],
            "e": entrada,
            "historial": entrada.history.select_related("changed_by"),
            "comentarios": entrada.comments.filter(deleted_at__isnull=True).select_related("author"),
            "estados_editables": ESTADOS_EDITABLES,
            "responsables": responsables,
            "can_edit": info.can("achievements", "edit"),
            "volver": self.request.path,
            "hoy": hoy.isoformat(),
        })
        return context


class TubeStatusView(ModalFormMixin, LoginRequiredMixin, ModulePermissionMixin, View):
    """Cambia el estatus de una solicitud (sin llegar a Realizado).

    Desde el tablero (arrastrar y soltar) responde JSON; desde un formulario
    redirige de vuelta con un mensaje. Queda en el historial con observación.
    """

    module = "achievements"
    action = "edit"

    @transaction.atomic
    def post(self, request, entry_id):
        entrada = locked_tube(tube_scope_for_request(request, entry_id), entry_id)
        nuevo = request.POST.get("status", "")
        notas = " ".join((request.POST.get("notes") or "").split())[:500]
        ok, texto = False, ""
        if entrada.status == TubeEntry.Status.DONE:
            texto = f"{entrada.code} ya está realizada."
        elif nuevo not in dict(ESTADOS_EDITABLES):
            texto = "Estatus no válido. Para marcar como Realizado hay que cerrar con foto y código."
        else:
            ok = True
            if entrada.status != nuevo:
                anterior = entrada.get_status_display()
                if entrada.source_task_id:
                    if nuevo == TubeEntry.Status.NOT_APPLICABLE:
                        messages.error(request, "La tarea se cierra mediante la aprobación final.")
                        return _volver(request)
                    Task.objects.filter(pk=entrada.source_task_id).update(
                        status="En Progreso" if nuevo == "in_progress" else "Pendiente")
                entrada.status = nuevo
                entrada.save(update_fields=["status", "updated_at"])
                registrar_cambio(entrada, TubeStatusChange.Kind.STATUS, request.user,
                                 de=anterior, a=entrada.get_status_display(), notas=notas)
                audit(request, "edit", module="achievements",
                    object_repr=f"Tubo {entrada.code}", detail=f"Estatus: {anterior} → {entrada.get_status_display()}")
            texto = f"{entrada.code}: estatus actualizado a {entrada.get_status_display()}."
        if _es_ajax(request):
            return JsonResponse(
                {"ok": ok, "message": texto, "status": entrada.status,
                 "label": entrada.get_status_display()},
                status=200 if ok else 400,
            )
        if ok:
            messages.success(request, texto)
        elif entrada.status == TubeEntry.Status.DONE:
            messages.info(request, texto)
        else:
            messages.error(request, texto)
        return _volver(request)


class TubeRescheduleView(ModalFormMixin, LoginRequiredMixin, ModulePermissionMixin, View):
    """Reprograma la fecha de compromiso con motivo (RF-019, diapositiva 13)."""

    module = "achievements"
    action = "edit"

    @transaction.atomic
    def post(self, request, entry_id):
        entrada = locked_tube(tube_scope_for_request(request, entry_id), entry_id)
        notas = " ".join((request.POST.get("notes") or "").split())[:500]
        campo = forms.DateField(required=True)
        try:
            nueva = campo.clean(request.POST.get("due_date"))
        except forms.ValidationError:
            nueva = None
        if entrada.status in (TubeEntry.Status.DONE, TubeEntry.Status.NOT_APPLICABLE):
            messages.error(request, f"{entrada.code} ya no está abierta: no se puede reprogramar.")
        elif nueva is None:
            messages.error(request, "Indica la nueva fecha de compromiso.")
        elif nueva < entrada.request_date:
            messages.error(request, "La nueva fecha no puede ser anterior a la fecha de solicitud.")
        elif len(notas) < MOTIVO_MIN:
            messages.error(request, "Indica el motivo de la reprogramación (y avisa al usuario).")
        else:
            anterior = entrada.due_date.strftime("%d-%m-%Y") if entrada.due_date else "Sin fecha"
            Task.objects.filter(pk=entrada.source_task_id).update(due_date=nueva)
            entrada.due_date = nueva
            entrada.save(update_fields=["due_date", "updated_at"])
            registrar_cambio(entrada, TubeStatusChange.Kind.RESCHEDULE, request.user,
                             de=anterior, a=nueva.strftime("%d-%m-%Y"), notas=notas)
            audit(request, "edit", module="achievements", object_repr=f"Tubo {entrada.code}",
                  detail=f"Compromiso {anterior} → {nueva:%d-%m-%Y}: {notas}")
            messages.success(request, f"{entrada.code}: compromiso reprogramado al {nueva:%d-%m-%Y}.")
        return _volver(request)


class TubeReassignView(ModalFormMixin, LoginRequiredMixin, ModulePermissionMixin, View):
    """Reasigna el responsable con motivo (HU-15: continuidad operativa)."""

    module = "achievements"
    action = "edit"

    @transaction.atomic
    def post(self, request, entry_id):
        entrada = locked_tube(tube_scope_for_request(request, entry_id), entry_id)
        notas = " ".join((request.POST.get("notes") or "").split())[:500]
        pk = request.POST.get("responsible", "")
        nuevo = None
        if pk.isdigit():
            nuevo = Employee.objects.filter(
                pk=int(pk), deleted_at__isnull=True, user__is_active=True,
                delegation_id=entrada.delegation_id,
            ).select_related("user").first()
        if entrada.status in (TubeEntry.Status.DONE, TubeEntry.Status.NOT_APPLICABLE):
            messages.error(request, f"{entrada.code} ya no está abierta: no se puede reasignar.")
        elif nuevo is None:
            messages.error(request, "Elige un funcionario activo de la misma delegación.")
        elif nuevo.pk == entrada.responsible_id:
            messages.info(request, f"{nuevo.full_name} ya es el responsable de {entrada.code}.")
        elif len(notas) < MOTIVO_MIN:
            messages.error(request, "Indica el motivo de la reasignación (vacaciones, licencia, carga...).")
        else:
            anterior = _nombre(entrada.responsible)
            Task.objects.filter(pk=entrada.source_task_id).update(assigned_to=nuevo)
            entrada.responsible = nuevo
            entrada.save(update_fields=["responsible", "updated_at"])
            registrar_cambio(entrada, TubeStatusChange.Kind.REASSIGN, request.user,
                             de=anterior, a=nuevo.full_name, notas=notas)
            audit(request, "edit", module="achievements", object_repr=f"Tubo {entrada.code}",
                  detail=f"Responsable {anterior} → {nuevo.full_name}: {notas}")
            messages.success(request, f"{entrada.code}: reasignada a {nuevo.full_name}.")
        return _volver(request)


class TubeCommentView(ModalFormMixin, LoginRequiredMixin, ModulePermissionMixin, View):
    """Comentario asociado a una solicitud (RF-035)."""

    module = "achievements"
    action = "view"

    def post(self, request, entry_id):
        entrada = get_object_or_404(tube_scope_for_request(request, entry_id), pk=entry_id)
        texto = (request.POST.get("text") or "").strip()
        if len(texto) < 2:
            messages.error(request, "Escribe el comentario antes de enviarlo.")
        elif len(texto) > 1000:
            messages.error(request, "El comentario no puede superar los 1000 caracteres.")
        else:
            RecordComment.objects.create(tube_entry=entrada, author=request.user, text=texto)
            messages.success(request, f"Comentario agregado a {entrada.code}.")
        return _volver(request)


class TubeCloseView(ModalFormMixin, LoginRequiredMixin, ModulePermissionMixin, View):
    """Cierra una solicitud como Realizada con foto de respaldo y código de verificación."""

    module = "achievements"
    action = "view"

    @transaction.atomic
    def post(self, request, entry_id):
        entrada = locked_tube(tube_scope_for_request(request, entry_id), entry_id)
        if entrada.source_task_id:
            if not access.can_review_activities(request.user):
                raise PermissionDenied
            task = entrada.source_task
            activities = task_activities(task.pk)
            if entrada.status == "done":
                return _volver(request)
            if not activities.exists() or activities.filter(approved=False).exists():
                messages.error(request, "Falta aprobar actividades antes de cerrar la tarea.")
                return _volver(request)
            proof = Evidence.alive.filter(activity__in=activities, is_validated=True).exclude(file="").first()
            entrada.proof_image = proof.file.name if proof and proof.file else entrada.proof_image
            entrada.status = "done"
            entrada.priority = False
            entrada.completed_at = timezone.now()
            entrada.save(update_fields=["status", "priority", "completed_at", "proof_image", "updated_at"])
            task.status = "Completada"
            task.save(update_fields=["status", "updated_at"])
            registrar_cambio(entrada, TubeStatusChange.Kind.CLOSED, request.user, "En revisión", "Realizada",
                             notas="Aprobación final de todas las actividades.")
            messages.success(request, "Tarea aprobada y cerrada.")
            return _volver(request)
        if not access.get_access(request).can("achievements", "edit"):
            raise PermissionDenied
        if entrada.status == TubeEntry.Status.DONE:
            messages.info(request, f"{entrada.code} ya está realizada.")
            return _volver(request)
        anterior = entrada.get_status_display()
        form = TubeCloseForm(request.POST, request.FILES, instance=entrada)
        if form.is_valid():
            entrada = form.save(commit=False)
            entrada.status = TubeEntry.Status.DONE
            entrada.completed_at = timezone.now()
            entrada.priority = False
            entrada.save()
            fuera = bool(entrada.due_date and timezone.localdate() > entrada.due_date)
            registrar_cambio(entrada, TubeStatusChange.Kind.CLOSED, request.user,
                             de=anterior, a=entrada.get_status_display(),
                             notas="Realizada fuera de plazo." if fuera else "")
            audit(request, "edit", module="achievements",
                object_repr=f"Tubo {entrada.code}", detail=f"Cerrada con foto por {request.user}")
            messages.success(request, f"{entrada.code} cerrada como realizada.")
        else:
            messages.error(request, f"No se pudo cerrar {entrada.code}: {_errores(form)}")
        return _volver(request)

