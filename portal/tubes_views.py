"""Tubos de trabajo: delegación, Antena y Cartas, con estados y código de verificación (3.6).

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

Tubo de compromisos completo (reglas en ``operaciones.tube_rules``):

- Asignación y reasignación de responsables, con aviso al nuevo responsable
  y filtros "Mis compromisos" y "Sin asignar".
- Control de estados y vencimientos: «No aplica» exige motivo, un
  compromiso cerrado solo cambia reabriéndolo con motivo, y el tablero
  filtra y cuenta vencidos, próximos a vencer y sin fecha.
- Cierre con foto y código más el resultado de la gestión; no se cierra con
  evidencias pendientes de validación.
- Evidencias (PDF o imagen) por compromiso y su validación por un
  verificador distinto de quien la subió y del responsable.
- Historial de cambios completo, incluida la edición de datos campo a campo.
"""
import os
from collections import Counter, defaultdict
from datetime import timedelta
from urllib.parse import urlencode

from django import forms
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.paginator import Paginator
from django.core.exceptions import PermissionDenied
from django.db.models import Count, Exists, Max, OuterRef, Q
from operaciones.models import Task, Activity, Evidence
from django.db import transaction
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views import View
from django.views.generic import TemplateView
from PIL import Image

from operaciones import rules, tube_rules
from operaciones.models import (
    Employee, Notice, RecordComment, ReviewStatus, TubeEntry, TubeEvidence, TubeStatusChange,
)
from sgr_core.models import CommunityOrganization, Delegation

from . import access
from .period_context import operational_records, transfer_history
from .access import ModulePermissionMixin
from .audit import audit
from .modal import ModalFormMixin, is_modal
from .modules import MODULE_ICONS, MODULE_LABELS
from .validators import ATTACHMENT_MAX_MB

POR_PAGINA = 25
#: Tarjetas por columna en el tablero (el resto se consulta en la planilla).
POR_COLUMNA = 60
#: Días antes del compromiso en que una solicitud se marca "próxima a vencer".
DIAS_PROXIMO_A_VENCER = tube_rules.DUE_SOON_DAYS
#: Porcentaje de solicitudes realizadas que exige la matriz (diapositiva 14).
UMBRAL_TUBO = 80
#: "Realizado" solo se alcanza cerrando con foto y código de verificación.
ESTADOS_EDITABLES = [
    (valor, etiqueta) for valor, etiqueta in TubeEntry.Status.choices
    if valor != TubeEntry.Status.DONE
]
ABIERTOS = (TubeEntry.Status.RECEIVED, TubeEntry.Status.PENDING, TubeEntry.Status.IN_PROGRESS)
#: Estados que se eligen en los selectores rápidos: «No aplica» se cierra
#: aparte, con motivo, y «Realizado» con foto y código.
ESTADOS_ABIERTOS = [
    (valor, etiqueta) for valor, etiqueta in TubeEntry.Status.choices if valor in ABIERTOS
]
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
MOTIVO_MIN = tube_rules.REASON_MIN
#: Filtro por responsable: valores especiales del parámetro ``resp``.
FILTROS_RESPONSABLE = {"mios": "Mis compromisos", "sin": "Sin asignar"}


def tubos_del_alcance(request):
    """Solicitudes visibles según rol y delegación activa."""
    role = access.get_role(request.user)
    active = access.get_active_delegation(request)
    qs = TubeEntry.alive.filter(source_task__deleted_at__isnull=True)
    if role is None or active is None:
        return qs.none()
    if active != access.ALL_DELEGATIONS:
        qs = qs.filter(delegation_id=active.pk)
    if role.scope == "own_records":
        qs = qs.filter(responsible__user_id=request.user.pk)
    return qs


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


def notificar(destinatario, titulo, texto, entrada, autor):
    """Aviso personal en la barra superior (no se avisa a uno mismo)."""
    if destinatario is None or destinatario.pk == getattr(autor, "pk", None):
        return None
    return Notice.objects.create(
        recipient=destinatario, title=titulo[:150], text=texto, delegation=entrada.delegation,
        url=reverse("tube_detail", args=[entrada.pk]),
        created_by=autor if getattr(autor, "is_authenticated", False) else None,
    )


def resumen_evidencias(entradas):
    """Agrega ``n_evidencias`` y ``n_por_validar`` a cada solicitud (una consulta)."""
    entradas = list(entradas)
    conteo = {
        fila["entry_id"]: fila
        for fila in TubeEvidence.alive.filter(entry_id__in=[e.pk for e in entradas])
        .values("entry_id")
        .annotate(total=Count("pk"), pendientes=Count("pk", filter=Q(review_status=ReviewStatus.PENDING)))
    }
    for entrada in entradas:
        fila = conteo.get(entrada.pk, {})
        entrada.n_evidencias = fila.get("total", 0)
        entrada.n_por_validar = fila.get("pendientes", 0)
    return entradas


class TubeListView(LoginRequiredMixin, ModulePermissionMixin, TemplateView):
    template_name = "portal/tubes.html"
    module = "achievements"
    action = "view"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        info = access.get_access(self.request)
        canal = self.request.GET.get("canal", "")
        estado = self.request.GET.get("estado", "")
        prio = self.request.GET.get("prio", "")
        resp = self.request.GET.get("resp", "")
        plazo = self.request.GET.get("plazo", "")
        vista = self.request.GET.get("vista", "")
        if vista not in VISTAS:
            vista = VISTAS[0]
        hoy = timezone.localdate()

        context["transfer_history"] = transfer_history(self.request, "tubes")
        base = operational_records(self.request)["tubes"]
        if canal in TubeEntry.Channel.values:
            base = base.filter(channel=canal)
        else:
            canal = ""
        if prio == "1":
            base = base.filter(priority=True)
        else:
            prio = ""

        # Responsable: mis compromisos, sin asignar o un funcionario puntual.
        role = access.get_role(self.request.user)
        ver_filtro_resp = role is not None and role.scope != "own_records"
        opciones_resp = []
        if ver_filtro_resp:
            opciones_resp = Employee.objects.filter(
                pk__in=base.filter(responsible__isnull=False).values("responsible_id"),
            ).select_related("user").order_by("user__first_name", "user__last_name")
        if resp == "mios":
            base = base.filter(responsible__user_id=self.request.user.pk)
        elif resp == "sin":
            base = base.filter(responsible__isnull=True)
        elif resp.isdigit():
            base = base.filter(responsible_id=int(resp))
        else:
            resp = ""

        # Vencimientos: los contadores se calculan antes de filtrar por plazo.
        plazos = tube_rules.due_counts(base, hoy)
        if plazo in tube_rules.DUE_FILTERS:
            base = tube_rules.filter_by_due(base, plazo, hoy)
        else:
            plazo = ""

        conteo = Counter(base.values_list("status", flat=True))
        validos = sum(n for st, n in conteo.items() if st != TubeEntry.Status.NOT_APPLICABLE)
        realizados = conteo.get(TubeEntry.Status.DONE, 0)
        porcentaje = _pct(realizados, validos)
        resumen = [(etiqueta, conteo.get(valor, 0)) for valor, etiqueta in TubeEntry.Status.choices]

        qs = base
        if estado in TubeEntry.Status.values:
            qs = qs.filter(status=estado)
        else:
            estado = ""
        live = Q(source_task__activities__deleted_at__isnull=True)
        approved = live & Q(source_task__activities__evidences__is_validated=True,
                            source_task__activities__evidences__deleted_at__isnull=True)
        qs = qs.select_related("delegation", "responsible__user", "organization").annotate(
            total_activities=Count("source_task__activities", filter=live, distinct=True),
            approved_activities=Count("source_task__activities", filter=approved, distinct=True),
        ).order_by("-request_date", "-pk")

        columnas, pagina = [], None
        if vista == "tablero":
            for valor, titulo, css in COLUMNAS_TABLERO:
                if estado and estado != valor:
                    continue
                orden = ("-completed_at", "-pk") if valor == TubeEntry.Status.DONE else ("-priority", "due_date", "request_date", "pk")
                tarjetas = resumen_evidencias(qs.filter(status=valor).order_by(*orden)[:POR_COLUMNA])
                for tarjeta in tarjetas:
                    tarjeta.siguiente = SIGUIENTE_ESTADO.get(tarjeta.status)
                    marcar_plazos(tarjeta, hoy)
                columnas.append({
                    "estado": valor, "titulo": titulo, "css": css,
                    "tarjetas": tarjetas, "total": conteo.get(valor, 0),
                })
        else:
            pagina = Paginator(qs, POR_PAGINA).get_page(self.request.GET.get("page"))
            pagina.object_list = resumen_evidencias(pagina.object_list)
            for entrada in pagina.object_list:
                marcar_plazos(entrada, hoy)
        filas_resumen, total_resumen = resumen_por_funcionario(base, hoy)

        active = access.get_active_delegation(self.request)
        delegaciones, responsables = [], []
        if info.can("achievements", "create"):
            delegaciones = access.allowed_delegations(self.request.user)
            responsables = Employee.objects.filter(
                deleted_at__isnull=True, user__is_active=True,
                delegation_id__in=[d.pk for d in delegaciones],
            ).select_related("user", "delegation").order_by("delegation__name", "user__first_name")

        filtros = {k: v for k, v in (
            ("canal", canal), ("estado", estado), ("prio", prio), ("resp", resp), ("plazo", plazo),
        ) if v}
        context.update({
            "resp": resp,
            "plazo": plazo,
            "plazos": plazos,
            "filtros_plazo": tube_rules.DUE_FILTERS.items(),
            "filtros_responsable": FILTROS_RESPONSABLE.items(),
            "ver_filtro_resp": ver_filtro_resp,
            "opciones_resp": opciones_resp,
            "estados_abiertos": ESTADOS_ABIERTOS,
            "url_plazo": {
                clave: "?" + urlencode({**{k: v for k, v in filtros.items() if k != "plazo"},
                                        "plazo": clave, "vista": vista})
                for clave in tube_rules.DUE_FILTERS
            },
            "active_module": "achievements",
            "module_label": MODULE_LABELS["achievements"],
            "module_icon": MODULE_ICONS["achievements"],
            "vista": vista,
            "columnas": columnas,
            "indicadores": indicadores(conteo),
            "sin_registros": not conteo or (estado and not conteo.get(estado)),
            "no_aplica": conteo.get(TubeEntry.Status.NOT_APPLICABLE, 0),
            "pagina": pagina,
            "canal": canal,
            "estado": estado,
            "prio": prio,
            "canales": TubeEntry.Channel.choices,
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
            "delegation", "channel", "title", "origin", "requester", "territory", "responsible",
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


#: Datos que se corrigen o completan después del ingreso. El responsable, la
#: fecha de compromiso y el estado tienen su propia acción (con motivo); la
#: delegación y la fecha de solicitud no cambian.
CAMPOS_EDITABLES = (
    "title", "channel", "origin", "requester", "contact_phone", "territory",
    "support_area", "letter_number", "organization", "notes",
)


class TubeEditForm(forms.ModelForm):
    class Meta:
        model = TubeEntry
        fields = list(CAMPOS_EDITABLES)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if "organization" in self.fields:
            self.fields["organization"].queryset = CommunityOrganization.alive.all()
            self.fields["organization"].required = False

    def clean(self):
        cleaned = super().clean()
        organizacion = cleaned.get("organization")
        if (organizacion and organizacion.delegation_id
                and organizacion.delegation_id != self.instance.delegation_id):
            self.add_error("organization", "La organización pertenece a otra delegación.")
        return cleaned


def _valor_legible(entrada, campo):
    """Valor de un campo como se muestra en el historial."""
    if campo == "organization":
        return entrada.organization.name if entrada.organization_id else ""
    if campo in ("channel", "origin"):
        return getattr(entrada, f"get_{campo}_display")()
    return " ".join(str(getattr(entrada, campo) or "").split())


def _campos_modificados(entrada, datos):
    """Campos editables cuyo valor enviado difiere del guardado."""
    modificados = []
    for campo in CAMPOS_EDITABLES:
        if campo not in datos:
            continue
        actual = getattr(entrada, TubeEntry._meta.get_field(campo).attname)
        actual = "" if actual is None else str(actual)
        if " ".join(datos.get(campo, "").split()) != " ".join(actual.split()):
            modificados.append(campo)
    return modificados


def _recortar(texto, largo=120):
    return texto if len(texto) <= largo else texto[: largo - 1] + "…"


#: Extensiones de imagen cuyo contenido se revisa con Pillow.
EXTENSIONES_IMAGEN = (".jpg", ".jpeg", ".png", ".webp")


class TubeEvidenceForm(forms.ModelForm):
    """Archivo de evidencia (PDF o imagen, máx. 5 MB) con su descripción."""

    class Meta:
        model = TubeEvidence
        fields = ["file", "description"]

    def clean_description(self):
        texto = tube_rules.clean_text(self.cleaned_data.get("description"), 200)
        if len(texto) < tube_rules.EVIDENCE_DESCRIPTION_MIN:
            raise forms.ValidationError("Describe qué muestra la evidencia (al menos 5 caracteres).")
        return texto

    def clean_file(self):
        """Revisa que el contenido calce con la extensión (PDF o imagen real).

        La extensión permitida y el peso los valida el modelo
        (``validate_attachment_file``) al terminar la validación del formulario.
        """
        archivo = self.cleaned_data.get("file")
        if not archivo or archivo.size > ATTACHMENT_MAX_MB * 1024 * 1024:
            return archivo
        extension = os.path.splitext(archivo.name or "")[1].lower()
        try:
            archivo.seek(0)
            if extension == ".pdf" and not archivo.read(5).startswith(b"%PDF-"):
                raise forms.ValidationError("El archivo no es un PDF válido.")
            if extension in EXTENSIONES_IMAGEN:
                try:
                    Image.open(archivo).verify()
                except Exception:
                    raise forms.ValidationError("El archivo no es una imagen válida.")
        finally:
            archivo.seek(0)
        return archivo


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
        form = TubeEntryForm(request.POST, delegations=access.allowed_delegations(request.user))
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
            if entrada.responsible_id:
                registrar_cambio(entrada, TubeStatusChange.Kind.ASSIGN, request.user,
                                 de="Sin asignar", a=entrada.responsible.full_name,
                                 notas="Asignada al ingresar la solicitud.")
                notificar(entrada.responsible.user, f"Te asignaron {entrada.code}",
                          f"{entrada.title}. Revisa el compromiso en el tubo.", entrada, request.user)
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


def reviewable_tubes(request):
    visible = tubos_del_alcance(request)
    if access.can_review_activities(request.user):
        visible = visible | TubeEntry.alive.filter(source_task__isnull=False, source_task__deleted_at__isnull=True)
    return visible


def locked_tube(queryset, pk):
    entry = get_object_or_404(queryset, pk=pk)
    if entry.source_task_id:
        Task.alive.select_for_update().get(pk=entry.source_task_id)
    return get_object_or_404(queryset.select_for_update(), pk=pk)


def locked_evidence(request, evidence_id):
    """Bloquea el compromiso y después la evidencia (mismo orden que al adjuntar)."""
    alcance = tubos_del_alcance(request)
    evidencia = get_object_or_404(TubeEvidence.alive, pk=evidence_id, entry__in=alcance)
    entrada = locked_tube(alcance, evidencia.entry_id)
    evidencia = get_object_or_404(TubeEvidence.alive.select_for_update(), pk=evidence_id, entry=entrada)
    evidencia.entry = entrada
    return evidencia, entrada


def task_activities(task_id):
    approved = Evidence.alive.filter(activity_id=OuterRef("pk"), is_validated=True)
    return Activity.alive.filter(task_id=task_id).annotate(approved=Exists(approved)).order_by("pk")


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
            reviewable_tubes(self.request).select_related(
                "delegation", "responsible__user", "organization", "carried_to_period",
            ),
            pk=self.kwargs["entry_id"],
        )
        hoy = timezone.localdate()
        marcar_plazos(entrada, hoy)
        info = access.get_access(self.request)
        user = self.request.user
        can_edit = info.can("achievements", "edit")
        responsables = Employee.objects.filter(
            deleted_at__isnull=True, user__is_active=True, delegation_id=entrada.delegation_id,
        ).select_related("user").order_by("user__first_name", "user__last_name")
        activities = list(task_activities(entrada.source_task_id).prefetch_related("evidences")) if entrada.source_task_id else []

        # Evidencias del compromiso (las tareas de la agenda usan las de cada actividad).
        evidencias = []
        if not entrada.source_task_id:
            evidencias = list(
                entrada.evidences.filter(deleted_at__isnull=True)
                .select_related("uploaded_by", "reviewed_by").order_by("sequence")
            )
            for ev in evidencias:
                ev.puede_validar = (ev.review_status == ReviewStatus.PENDING
                                    and tube_rules.can_review_evidence(ev, user))
                ev.puede_quitar = not tube_rules.evidence_removal_error(ev, user, can_edit)
        puede_editar_datos = can_edit and not tube_rules.edit_error(entrada)
        context.update({
            "activities": activities, "approved_count": sum(activity.approved for activity in activities),
            "can_review": access.can_review_activities(user),
            "active_module": "achievements",
            "module_label": MODULE_LABELS["achievements"],
            "e": entrada,
            "historial": entrada.history.select_related("changed_by"),
            "comentarios": entrada.comments.filter(deleted_at__isnull=True).select_related("author"),
            "estados_editables": ESTADOS_EDITABLES,
            "estados_abiertos": ESTADOS_ABIERTOS,
            "responsables": responsables,
            "can_edit": can_edit,
            "abierta": tube_rules.is_open(entrada),
            "evidencias": evidencias,
            "evidencias_pendientes": sum(ev.review_status == ReviewStatus.PENDING for ev in evidencias),
            "puede_subir_evidencia": not tube_rules.evidence_upload_error(entrada, user, can_edit),
            "max_evidencias": tube_rules.MAX_EVIDENCES,
            "es_verificador": rules.is_verifier(user),
            "puede_reabrir": (can_edit and not entrada.source_task_id
                              and entrada.status in tube_rules.CLOSED_STATUSES),
            "puede_editar_datos": puede_editar_datos,
            "canales": TubeEntry.Channel.choices,
            "origenes": TubeEntry.Origin.choices,
            "canal_valido": entrada.channel in TubeEntry.Channel.values,
            "origen_valido": entrada.origin in TubeEntry.Origin.values,
            "reprogramaciones": entrada.history.filter(
                Q(kind=TubeStatusChange.Kind.RESCHEDULE)
                | Q(kind=TubeStatusChange.Kind.UPDATED, to_value__contains=ETIQUETA_COMPROMISO)
            ).count(),
            # En la ventana emergente, cada acción vuelve a la misma ficha
            # (sigue abierta) para poder hacer varias seguidas.
            "volver": self.request.path + ("?modal=1" if is_modal(self.request) else ""),
            "hoy": hoy.isoformat(),
        })
        return context


class TubeStatusView(ModalFormMixin, LoginRequiredMixin, ModulePermissionMixin, View):
    """Cambia el estatus de una solicitud (sin llegar a Realizado).

    Desde el tablero (arrastrar y soltar) responde JSON; desde un formulario
    redirige de vuelta con un mensaje. Queda en el historial con observación.
    Pasar a «No aplica» es un cierre: exige motivo y queda como resultado del
    cierre. Un compromiso cerrado no cambia de estado (se reabre con motivo).
    """

    module = "achievements"
    action = "edit"

    @transaction.atomic
    def post(self, request, entry_id):
        entrada = locked_tube(tubos_del_alcance(request), entry_id)
        nuevo = request.POST.get("status", "")
        notas = tube_rules.clean_text(request.POST.get("notes"))
        texto = tube_rules.status_change_error(entrada, nuevo, notas)
        ok = not texto
        if ok:
            if entrada.status != nuevo:
                anterior = entrada.get_status_display()
                campos = ["status", "updated_at"]
                kind = TubeStatusChange.Kind.STATUS
                if entrada.source_task_id:
                    Task.objects.filter(pk=entrada.source_task_id).update(
                        status="En Progreso" if nuevo == "in_progress" else "Pendiente")
                if nuevo == TubeEntry.Status.NOT_APPLICABLE:
                    kind = TubeStatusChange.Kind.DISCARDED
                    entrada.closure_notes = notas
                    campos.append("closure_notes")
                entrada.status = nuevo
                entrada.save(update_fields=campos)
                registrar_cambio(entrada, kind, request.user,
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
        entrada = locked_tube(tubos_del_alcance(request), entry_id)
        notas = tube_rules.clean_text(request.POST.get("notes"))
        campo = forms.DateField(required=True)
        try:
            nueva = campo.clean(request.POST.get("due_date"))
        except forms.ValidationError:
            nueva = None
        error = tube_rules.reschedule_error(entrada, nueva, notas)
        if error:
            messages.error(request, error)
        else:
            anterior = entrada.due_date.strftime("%d-%m-%Y") if entrada.due_date else "Sin fecha"
            Task.objects.filter(pk=entrada.source_task_id).update(due_date=nueva)
            entrada.due_date = nueva
            entrada.save(update_fields=["due_date", "updated_at"])
            registrar_cambio(entrada, TubeStatusChange.Kind.RESCHEDULE, request.user,
                             de=anterior, a=nueva.strftime("%d-%m-%Y"), notas=notas)
            audit(request, "edit", module="achievements", object_repr=f"Tubo {entrada.code}",
                  detail=f"Compromiso {anterior} → {nueva:%d-%m-%Y}: {notas}")
            if entrada.responsible_id:
                notificar(entrada.responsible.user, f"{entrada.code}: nuevo plazo {nueva:%d-%m-%Y}",
                          f"Compromiso reprogramado desde {anterior}. Motivo: {notas}", entrada, request.user)
            messages.success(request, f"{entrada.code}: compromiso reprogramado al {nueva:%d-%m-%Y}.")
        return _volver(request)


class TubeReassignView(ModalFormMixin, LoginRequiredMixin, ModulePermissionMixin, View):
    """Asigna o reasigna el responsable (HU-15: continuidad operativa).

    La primera asignación no exige motivo; la reasignación sí. El nuevo
    responsable recibe un aviso y, si había uno anterior, también se le avisa.
    """

    module = "achievements"
    action = "edit"

    @transaction.atomic
    def post(self, request, entry_id):
        entrada = locked_tube(tubos_del_alcance(request), entry_id)
        notas = tube_rules.clean_text(request.POST.get("notes"))
        pk = request.POST.get("responsible", "")
        nuevo = None
        if pk.isdigit():
            nuevo = Employee.objects.filter(
                pk=int(pk), deleted_at__isnull=True, user__is_active=True,
                delegation_id=entrada.delegation_id,
            ).select_related("user").first()
        error = tube_rules.assignment_error(entrada, nuevo, notas)
        if nuevo is not None and nuevo.pk == entrada.responsible_id and tube_rules.is_open(entrada):
            messages.info(request, f"{nuevo.full_name} ya es el responsable de {entrada.code}.")
        elif error:
            messages.error(request, error)
        else:
            anterior_emp = entrada.responsible
            anterior = _nombre(anterior_emp)
            primera = anterior_emp is None
            Task.objects.filter(pk=entrada.source_task_id).update(assigned_to=nuevo)
            entrada.responsible = nuevo
            entrada.save(update_fields=["responsible", "updated_at"])
            kind = TubeStatusChange.Kind.ASSIGN if primera else TubeStatusChange.Kind.REASSIGN
            registrar_cambio(entrada, kind, request.user, de=anterior, a=nuevo.full_name, notas=notas)
            audit(request, "edit", module="achievements", object_repr=f"Tubo {entrada.code}",
                  detail=f"Responsable {anterior} → {nuevo.full_name}" + (f": {notas}" if notas else ""))
            notificar(nuevo.user, f"Te asignaron {entrada.code}",
                      f"{entrada.title}." + (f" Motivo: {notas}" if notas else ""), entrada, request.user)
            if anterior_emp is not None:
                notificar(anterior_emp.user, f"{entrada.code} pasó a {nuevo.full_name}",
                          f"Motivo: {notas}", entrada, request.user)
            verbo = "asignada" if primera else "reasignada"
            messages.success(request, f"{entrada.code}: {verbo} a {nuevo.full_name}.")
        return _volver(request)


class TubeCommentView(ModalFormMixin, LoginRequiredMixin, ModulePermissionMixin, View):
    """Comentario asociado a una solicitud (RF-035)."""

    module = "achievements"
    action = "view"

    def post(self, request, entry_id):
        entrada = get_object_or_404(tubos_del_alcance(request), pk=entry_id)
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
        entrada = locked_tube(reviewable_tubes(request), entry_id)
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
        pendientes = entrada.evidences.filter(
            deleted_at__isnull=True, review_status=ReviewStatus.PENDING,
        ).count()
        error = tube_rules.closure_error(entrada, pendientes)
        if error:
            messages.error(request, error)
            return _volver(request)
        anterior = entrada.get_status_display()
        resultado = tube_rules.clean_text(request.POST.get("notes"), 1000)
        form = TubeCloseForm(request.POST, request.FILES, instance=entrada)
        if form.is_valid():
            entrada = form.save(commit=False)
            entrada.status = TubeEntry.Status.DONE
            entrada.completed_at = timezone.now()
            entrada.priority = False
            entrada.closure_notes = resultado
            entrada.save()
            fuera = bool(entrada.due_date and timezone.localdate() > entrada.due_date)
            notas = " ".join(texto for texto in (resultado, "Realizada fuera de plazo." if fuera else "") if texto)
            registrar_cambio(entrada, TubeStatusChange.Kind.CLOSED, request.user,
                             de=anterior, a=entrada.get_status_display(), notas=notas)
            audit(request, "edit", module="achievements",
                object_repr=f"Tubo {entrada.code}", detail=f"Cerrada con foto por {request.user}")
            if entrada.responsible_id:
                notificar(entrada.responsible.user, f"{entrada.code} cerrada como realizada",
                          resultado or entrada.title, entrada, request.user)
            messages.success(request, f"{entrada.code} cerrada como realizada.")
        else:
            messages.error(request, f"No se pudo cerrar {entrada.code}: {_errores(form)}")
        return _volver(request)


class TubeReopenView(ModalFormMixin, LoginRequiredMixin, ModulePermissionMixin, View):
    """Reabre un compromiso cerrado (Realizado o «No aplica») con motivo.

    Vuelve a «En proceso» si estaba realizado y a «Pendiente» si no aplicaba.
    Se borran la fecha de realización y el resultado del cierre (el historial
    los conserva) y se avisa al responsable.
    """

    module = "achievements"
    action = "edit"

    @transaction.atomic
    def post(self, request, entry_id):
        entrada = locked_tube(tubos_del_alcance(request), entry_id)
        notas = tube_rules.clean_text(request.POST.get("notes"))
        error = tube_rules.reopen_error(entrada, notas)
        if error:
            messages.error(request, error)
            return _volver(request)
        anterior = entrada.get_status_display()
        entrada.status = tube_rules.REOPEN_TARGET[entrada.status]
        entrada.completed_at = None
        entrada.closure_notes = ""
        entrada.save(update_fields=["status", "completed_at", "closure_notes", "updated_at"])
        registrar_cambio(entrada, TubeStatusChange.Kind.REOPENED, request.user,
                         de=anterior, a=entrada.get_status_display(), notas=notas)
        audit(request, "edit", module="achievements", object_repr=f"Tubo {entrada.code}",
              detail=f"Reabierta: {anterior} → {entrada.get_status_display()}: {notas}")
        if entrada.responsible_id:
            notificar(entrada.responsible.user, f"{entrada.code} fue reabierta",
                      f"Motivo: {notas}", entrada, request.user)
        messages.success(request, f"{entrada.code} reabierta: queda «{entrada.get_status_display()}».")
        return _volver(request)


class TubeEditView(ModalFormMixin, LoginRequiredMixin, ModulePermissionMixin, View):
    """Corrige o completa los datos de un compromiso abierto.

    Cada campo modificado queda en el historial con su valor anterior y el
    nuevo (p. ej., el teléfono del solicitante que se agregó después).
    """

    module = "achievements"
    action = "edit"

    @transaction.atomic
    def post(self, request, entry_id):
        entrada = locked_tube(tubos_del_alcance(request), entry_id)
        error = tube_rules.edit_error(entrada)
        if error:
            messages.error(request, error)
            return _volver(request)
        antes = {campo: _valor_legible(entrada, campo) for campo in CAMPOS_EDITABLES}
        form = TubeEditForm(request.POST, instance=entrada)
        if not form.is_valid():
            messages.error(request, f"No se pudieron guardar los datos de {entrada.code}: {_errores(form)}")
            return _volver(request)
        cambios = []
        for campo in CAMPOS_EDITABLES:
            despues = _valor_legible(form.instance, campo)
            if despues != antes[campo]:
                cambios.append((str(TubeEntry._meta.get_field(campo).verbose_name), antes[campo], despues))
        if not cambios:
            messages.info(request, f"{entrada.code}: no hubo cambios en los datos.")
            return _volver(request)
        entrada = form.save()
        detalle = "; ".join(
            f"{etiqueta}: «{_recortar(de) or '—'}» → «{_recortar(a) or '—'}»" for etiqueta, de, a in cambios
        )
        registrar_cambio(entrada, TubeStatusChange.Kind.EDITED, request.user,
                         a=", ".join(etiqueta for etiqueta, _, _ in cambios), notas=detalle)
        audit(request, "edit", module="achievements", object_repr=f"Tubo {entrada.code}",
              detail=f"Datos editados: {detalle}"[:1000])
        messages.success(request, f"{entrada.code}: datos actualizados.")
        return _volver(request)


#: Nombres de cada parte del formulario conjunto (aparecen en el historial).
ETIQUETA_ESTADO = "Estado"
ETIQUETA_COMPROMISO = "Fecha de compromiso"
ETIQUETA_RESPONSABLE = "Responsable"


class TubeUpdateView(ModalFormMixin, LoginRequiredMixin, ModulePermissionMixin, View):
    """Guarda de una vez estado, fecha de compromiso, responsable y datos.

    Se puede cambiar una sola cosa o varias: todo se valida junto (si algo
    falla no se guarda nada) y queda como un solo registro en el historial,
    con cada valor anterior y el nuevo. El motivo es obligatorio al
    reprogramar o reasignar, igual que en las acciones por separado.
    """

    module = "achievements"
    action = "edit"

    @transaction.atomic
    def post(self, request, entry_id):
        entrada = locked_tube(tubos_del_alcance(request), entry_id)
        if not tube_rules.is_open(entrada):
            messages.error(request, f"{entrada.code} está cerrada: reábrela para modificarla.")
            return _volver(request)
        motivo = tube_rules.clean_text(request.POST.get("reason"))
        errores = []
        # (tipo de historial, etiqueta, valor anterior, valor nuevo)
        cambios = []

        # Estado (solo entre estados abiertos; los cierres tienen su botón).
        nuevo_estado = request.POST.get("status") or entrada.status
        if nuevo_estado != entrada.status:
            if nuevo_estado not in ABIERTOS:
                errores.append("Estado no válido: «Realizado» y «No aplica» se cierran con sus propios botones.")
            else:
                error = tube_rules.status_change_error(entrada, nuevo_estado, motivo)
                if error:
                    errores.append(error)
                else:
                    cambios.append((TubeStatusChange.Kind.STATUS, ETIQUETA_ESTADO,
                                    entrada.get_status_display(), dict(TubeEntry.Status.choices)[nuevo_estado]))

        # Fecha de compromiso.
        nueva_fecha = entrada.due_date
        texto_fecha = (request.POST.get("due_date") or "").strip()
        if texto_fecha:
            try:
                nueva_fecha = forms.DateField().clean(texto_fecha)
            except forms.ValidationError:
                errores.append("La fecha de compromiso no es válida.")
                nueva_fecha = entrada.due_date
        elif entrada.due_date and "due_date" in request.POST:
            errores.append("La fecha de compromiso no se puede quitar: elige una nueva.")
        if nueva_fecha != entrada.due_date:
            error = tube_rules.reschedule_error(entrada, nueva_fecha, motivo)
            if error:
                errores.append(error)
            else:
                anterior = entrada.due_date.strftime("%d-%m-%Y") if entrada.due_date else "Sin fecha"
                cambios.append((TubeStatusChange.Kind.RESCHEDULE, ETIQUETA_COMPROMISO,
                                anterior, nueva_fecha.strftime("%d-%m-%Y")))

        # Responsable (no se puede dejar sin asignar).
        anterior_resp = entrada.responsible
        nuevo_resp = anterior_resp
        pk = request.POST.get("responsible", "")
        if pk and pk != str(entrada.responsible_id or ""):
            nuevo_resp = None
            if pk.isdigit():
                nuevo_resp = Employee.objects.filter(
                    pk=int(pk), deleted_at__isnull=True, user__is_active=True,
                    delegation_id=entrada.delegation_id,
                ).select_related("user").first()
            error = tube_rules.assignment_error(entrada, nuevo_resp, motivo)
            if error:
                errores.append(error)
                nuevo_resp = anterior_resp
            else:
                kind = TubeStatusChange.Kind.REASSIGN if anterior_resp else TubeStatusChange.Kind.ASSIGN
                cambios.append((kind, ETIQUETA_RESPONSABLE, _nombre(anterior_resp), nuevo_resp.full_name))

        # Datos del compromiso (solo si se enviaron y se pueden editar).
        # Solo se validan los campos que cambiaron: un valor antiguo que ya no
        # está entre las opciones (p. ej., un canal de datos de prueba) no se
        # toca si nadie lo modificó.
        modificados = []
        if "title" in request.POST and not tube_rules.edit_error(entrada):
            modificados = _campos_modificados(entrada, request.POST)
        if modificados:
            antes = {campo: _valor_legible(entrada, campo) for campo in CAMPOS_EDITABLES}
            clase = forms.modelform_factory(TubeEntry, form=TubeEditForm, fields=modificados)
            form = clase(request.POST, instance=entrada)
            if form.is_valid():
                for campo in CAMPOS_EDITABLES:
                    despues = _valor_legible(form.instance, campo)
                    if despues != antes[campo]:
                        etiqueta = str(TubeEntry._meta.get_field(campo).verbose_name)
                        cambios.append((TubeStatusChange.Kind.EDITED, etiqueta, antes[campo], despues))
            else:
                errores.append(_errores(form))

        if errores:
            messages.error(request, f"No se guardó ningún cambio en {entrada.code}: " + " ".join(
                texto if texto.endswith(".") else texto + "." for texto in errores))
            return _volver(request)
        if not cambios:
            messages.info(request, f"{entrada.code}: no hubo cambios que guardar.")
            return _volver(request)

        # Aplicar todo junto.
        tarea = {}
        if nuevo_estado != entrada.status:
            entrada.status = nuevo_estado
            tarea["status"] = "En Progreso" if nuevo_estado == TubeEntry.Status.IN_PROGRESS else "Pendiente"
        if nueva_fecha != entrada.due_date:
            entrada.due_date = nueva_fecha
            tarea["due_date"] = nueva_fecha
        if nuevo_resp is not anterior_resp:
            entrada.responsible = nuevo_resp
            tarea["assigned_to"] = nuevo_resp
        if entrada.source_task_id and tarea:
            Task.objects.filter(pk=entrada.source_task_id).update(**tarea)
        entrada.save()

        # Un solo registro en el historial.
        tipos = {kind for kind, _, _, _ in cambios}
        detalle = "; ".join(
            f"{etiqueta}: «{_recortar(de) or '—'}» → «{_recortar(a) or '—'}»" for _, etiqueta, de, a in cambios
        )
        if len(cambios) == 1 and tipos != {TubeStatusChange.Kind.EDITED}:
            kind, _, de, a = cambios[0]
            registrar_cambio(entrada, kind, request.user, de=de, a=a, notas=motivo)
        else:
            kind = tipos.pop() if len(tipos) == 1 else TubeStatusChange.Kind.UPDATED
            notas = detalle + (f". Motivo: {motivo}" if motivo else "")
            registrar_cambio(entrada, kind, request.user,
                             a=", ".join(etiqueta for _, etiqueta, _, _ in cambios), notas=notas)
        audit(request, "edit", module="achievements", object_repr=f"Tubo {entrada.code}",
              detail=(detalle + (f". Motivo: {motivo}" if motivo else ""))[:1000])

        # Avisos al responsable (nuevo y anterior).
        cola = f" Motivo: {motivo}" if motivo else ""
        if nuevo_resp is not anterior_resp:
            notificar(nuevo_resp.user, f"Te asignaron {entrada.code}", f"{entrada.title}.{cola}",
                      entrada, request.user)
            if anterior_resp is not None:
                notificar(anterior_resp.user, f"{entrada.code} pasó a {nuevo_resp.full_name}",
                          cola.strip() or entrada.title, entrada, request.user)
        elif tarea.get("due_date") and entrada.responsible_id:
            notificar(entrada.responsible.user, f"{entrada.code}: nuevo plazo {nueva_fecha:%d-%m-%Y}",
                      f"Compromiso reprogramado.{cola}", entrada, request.user)

        etiquetas = [etiqueta.lower() for _, etiqueta, _, _ in cambios]
        plural = "s" if len(cambios) != 1 else ""
        messages.success(request, f"{entrada.code}: {len(cambios)} cambio{plural} guardado{plural} "
                                  f"({', '.join(etiquetas)}).")
        return _volver(request)


class TubeEvidenceCreateView(ModalFormMixin, LoginRequiredMixin, ModulePermissionMixin, View):
    """Adjunta una evidencia (PDF o imagen) a un compromiso abierto.

    La sube el responsable o quien edita el tubo; queda pendiente de
    validación y el archivo se guarda con el código del compromiso
    (``tubos/evidencias/AAAA/MM/TUB-00012_<archivo>``).
    """

    module = "achievements"
    action = "view"

    @transaction.atomic
    def post(self, request, entry_id):
        entrada = locked_tube(tubos_del_alcance(request), entry_id)
        can_edit = access.get_access(request).can("achievements", "edit")
        if not tube_rules.can_upload_evidence(entrada, request.user, can_edit):
            raise PermissionDenied
        error = tube_rules.evidence_upload_error(entrada, request.user, can_edit)
        if error:
            messages.error(request, error)
            return _volver(request)
        form = TubeEvidenceForm(request.POST, request.FILES)
        if not form.is_valid():
            messages.error(request, f"No se pudo adjuntar la evidencia: {_errores(form)}")
            return _volver(request)
        evidencia = form.save(commit=False)
        evidencia.entry = entrada
        evidencia.uploaded_by = request.user
        ultimo = TubeEvidence.objects.filter(entry=entrada).aggregate(n=Max("sequence"))["n"] or 0
        evidencia.sequence = ultimo + 1
        evidencia.save()
        registrar_cambio(entrada, TubeStatusChange.Kind.EVIDENCE, request.user,
                         a=f"{evidencia.label} adjuntada",
                         notas=f"{evidencia.description} ({evidencia.file_name})")
        audit(request, "create", module="achievements", object_repr=f"Tubo {entrada.code}",
              detail=f"{evidencia.label} adjuntada por {request.user}")
        messages.success(request, f"{evidencia.label} adjuntada a {entrada.code}: queda pendiente de validación.")
        return _volver(request)


class TubeEvidenceDeleteView(ModalFormMixin, LoginRequiredMixin, ModulePermissionMixin, View):
    """Quita (borrado lógico) una evidencia pendiente subida por error."""

    module = "achievements"
    action = "view"

    @transaction.atomic
    def post(self, request, evidence_id):
        evidencia, entrada = locked_evidence(request, evidence_id)
        can_edit = access.get_access(request).can("achievements", "edit")
        error = tube_rules.evidence_removal_error(evidencia, request.user, can_edit)
        if error:
            messages.error(request, error)
            return _volver(request)
        evidencia.deleted_at = timezone.now()
        evidencia.save(update_fields=["deleted_at", "updated_at"])
        motivo = tube_rules.clean_text(request.POST.get("notes"))
        registrar_cambio(entrada, TubeStatusChange.Kind.EVIDENCE, request.user,
                         de=evidencia.label, a="Quitada",
                         notas=" ".join(t for t in (evidencia.file_name + ".", motivo) if t))
        audit(request, "delete", module="achievements", object_repr=f"Tubo {entrada.code}",
              detail=f"{evidencia.label} quitada por {request.user}")
        messages.success(request, f"{evidencia.label} quitada de {entrada.code}.")
        return _volver(request)


class TubeEvidenceReviewView(ModalFormMixin, LoginRequiredMixin, ModulePermissionMixin, View):
    """Valida una evidencia: aprobar, rechazar o pedir corrección (solo POST).

    Decide un verificador (Delegado o superior) que no subió la evidencia ni
    es el responsable del compromiso (segregación de funciones). Rechazar o
    pedir corrección exige observación, que se avisa a quien la subió.
    """

    module = "achievements"
    action = "view"

    @transaction.atomic
    def post(self, request, evidence_id):
        if not rules.is_verifier(request.user):
            raise PermissionDenied
        evidencia, entrada = locked_evidence(request, evidence_id)
        decision = request.POST.get("decision", "")
        notas = tube_rules.clean_text(request.POST.get("notes"))
        error = tube_rules.evidence_review_error(evidencia, request.user, decision, notas)
        if error:
            messages.error(request, error)
            return _volver(request)
        tube_rules.apply_evidence_review(evidencia, request.user, decision, notas)
        etiqueta = evidencia.get_review_status_display()
        registrar_cambio(entrada, TubeStatusChange.Kind.REVIEW, request.user,
                         de=f"{evidencia.label}: pendiente", a=etiqueta,
                         notas=notas)
        audit(request, "validate", module="achievements", object_repr=f"Tubo {entrada.code}",
              detail=f"{evidencia.label}: {etiqueta} por {request.user}" + (f" · {notas}" if notas else ""))
        resumen = f"{entrada.code} · {evidencia.label}: {etiqueta.lower()}"
        if decision != ReviewStatus.APPROVED and evidencia.uploaded_by_id:
            notificar(evidencia.uploaded_by, resumen, notas, entrada, request.user)
        messages.success(request, f"{resumen}.")
        return _volver(request)

