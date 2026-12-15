from django import forms
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db import transaction
from django.db.models import Case, F, IntegerField, Prefetch, Q, Value, When
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.http import urlencode
from django.views import View
from django.views.generic import TemplateView, RedirectView
from django.utils import timezone
from operaciones.models import Activity, Employee, Evidence, Task
from operaciones.tareas_tubos import guardar_evidencia_actividad, guardar_tarea_en_tubo, vincular_tubo
from operaciones.calculos import periodo_vigente
from operaciones.models import Notice, TubeEntry
from portal.validators import validate_image_file
from django.core.exceptions import PermissionDenied, ValidationError
from sgr_core.models import Delegation, InstitutionalGoal, ProjectItem


from . import access
from .period_context import operational_records, transfer_history
from .access import ModulePermissionMixin
from .modules import MODULE_ICONS, MODULE_LABELS
from .audit import audit
from .modal import ModalFormMixin, is_modal
from .institutional_goals import scoped_goals


class KanbanRedirectView(LoginRequiredMixin, RedirectView):
    """Redirige el Kanban al Tubo de Trabajo.

    Se mantiene la URL con name='kanban_tasks' para que cualquier
    ``{% url 'kanban_tasks' %}`` o ``reverse('kanban_tasks')`` siga
    funcionando, pero el destino es ahora /cumplimiento/tubos/.
    """

    pattern_name = "tubes"
    permanent = False

    def get_redirect_url(self, *args, **kwargs):
        messages.info(
            self.request,
            "El Kanban fue reemplazado por el Tubo de Trabajo.",
        )
        return super().get_redirect_url(*args, **kwargs)


class KanbanTaskStatusChangeRedirectView(LoginRequiredMixin, ModulePermissionMixin, View):
    """Redirige el cambio de estado de tarea (kanban) al Tubo de Trabajo.

    Mantiene el name='kanban_task_status_change' para no romper formularios
    o enlaces antiguos. No modifica ninguna tarea; solo avisa y redirige.
    """

    module = "tasks"
    action = "edit"

    def post(self, request, task_id):
        messages.warning(
            request,
            "El Kanban fue reemplazado por el Tubo de Trabajo. "
            "Gestiona los estados en /cumplimiento/tubos/.",
        )
        return redirect("tubes")

def tareas_del_alcance(request):
    """Tareas que el usuario puede ver según su rol y la delegación activa."""
    role = access.get_role(request.user)
    from .tubes_views import tube_delegations

    qs = Task.alive.filter(
        goal__deleted_at__isnull=True,
        goal__delegation_id__in=[d.pk for d in tube_delegations(request.user)],
    )
    qs = qs.filter(Q(tube_entry__isnull=True) | Q(tube_entry__delegation_id=F("goal__delegation_id")))
    if role is None:
        return qs.none()
    own = Q(assigned_to__user_id=request.user.pk)
    if role.scope == "own_records":
        qs = qs.filter(own)
    if not access.can_access_letters(request.user):
        qs = qs.filter(own | ~Q(tube_entry__channel=TubeEntry.Channel.LETTERS))
    return qs

def items_de_la_tarea(tarea):
    """Ítems de la matriz del cargo del responsable (vacío si no tiene cargo)."""
    empleado = tarea.assigned_to
    if empleado is None or empleado.position_id is None:
        return ProjectItem.objects.none()
    return ProjectItem.objects.filter(
        position_goals__position_id=empleado.position_id, deleted_at__isnull=True,
    ).distinct().order_by("code")

class AgendaView(LoginRequiredMixin, ModulePermissionMixin, TemplateView):
    template_name = "portal/agenda.html"
    module = "tasks"
    action = "view"

    def _tareas(self):
        """Tareas visibles según rol, delegación activa y filtro de estado."""
        from .search_filters import matching
        qs = matching(operational_records(self.request)["tasks"], self.request.GET.get("q",""),
                      "TAR", "title", "description", "goal__name", "goal__delegation__name",
                      "assigned_to__user__first_name", "assigned_to__user__last_name")

        estado = self.request.GET.get("estado", "")
        if estado in dict(Task._meta.get_field("status").choices):
            qs = qs.filter(status=estado)

        actividades = Prefetch(
            "activities",
            queryset=Activity.objects.filter(deleted_at__isnull=True)
            .select_related("item")
            .order_by("execution_date", "pk")
            .prefetch_related(
                Prefetch("evidences", queryset=Evidence.objects.filter(deleted_at__isnull=True))
            ),
        )
        return (
            qs.select_related("goal__period", "assigned_to__user", "tube_entry__intake_period")
            .prefetch_related(actividades)
            .annotate(
                _overdue=Case(
                    When(status__in=("Pendiente", "En Progreso"), due_date__lt=timezone.localdate(), then=Value(0)),
                    When(tube_entry__priority=True, then=Value(1)),
                    default=Value(2),
                    output_field=IntegerField(),
                )
            )
            .order_by("_overdue", "due_date", "pk")
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        info = access.get_access(self.request)

        context["transfer_history"] = transfer_history(self.request, "tasks")
        if access.get_role(self.request.user).code == "ROL02":
            from operaciones.periodos import tubos_del_periodo
            from .period_context import active_period

            from .tubes_views import tubos_del_alcance

            review = tubos_del_alcance(self.request).filter(source_task__deleted_at__isnull=True,
                                            source_task__activities__deleted_at__isnull=True,
                                            source_task__activities__isnull=False).exclude(status="done")
            period = active_period(self.request)
            if period:
                review = review.filter(tubos_del_periodo(period))
            context["review_tasks"] = review.select_related("delegation").distinct()
        tareas = list(self._tareas())
        puede_reasignar = info.can("tasks", "edit")
        candidatos = {}
        for tarea in tareas:
            tarea.is_overdue = tarea.status in ("Pendiente", "En Progreso") and tarea.due_date < timezone.localdate()
            tarea.items_matriz = list(items_de_la_tarea(tarea))
            tarea.reasignaciones = list(
                tarea.reassignments.select_related("original_employee__user", "reassigned_employee__user")
                .order_by("-reassigned_at")[:3]
            )
            if puede_reasignar and (access.can_access_letters(self.request.user) or
                                     getattr(getattr(tarea, "tube_entry", None), "channel", None) != TubeEntry.Channel.LETTERS):
                deleg_id = tarea.goal.delegation_id
                if deleg_id not in candidatos:
                    candidatos[deleg_id] = list(
                        Employee.objects.filter(
                            deleted_at__isnull=True, user__is_active=True, delegation_id=deleg_id,
                        ).select_related("user").order_by("user__first_name", "user__last_name")
                    )
                tarea.candidatos = [e for e in candidatos[deleg_id] if e.pk != tarea.assigned_to_id]
            for actividad in tarea.activities.all():
                evidencias = list(actividad.evidences.all())
                actividad.lista_evidencias = evidencias
                actividad.n_evidencias = len(evidencias)
                actividad.n_validadas = sum(1 for e in evidencias if e.is_validated)

        can_assign = access.can_assign_tasks(self.request)
        task_form = TaskForm(request=self.request) if can_assign else None
        can_create_task = bool(
            task_form
            and task_form.fields["goal"].queryset.exists()
            and task_form.fields["assigned_to"].queryset.exists()
        )
        context.update({
            "active_module": "tasks",
            "module_label": MODULE_LABELS["tasks"],
            "module_icon": MODULE_ICONS["tasks"],
            "tareas": tareas,
            "estado": self.request.GET.get("estado", ""),
            "estados": Task._meta.get_field("status").choices,
            "can_create": info.can("tasks", "create"),
            "can_assign": can_assign,
            "can_create_task": can_create_task,
            "can_review": access.can_review_activities(self.request.user),
            "can_edit": info.can("tasks", "edit"),
        })
        return context


class DelegationSelect(forms.Select):
    def create_option(self, name, value, *args, **kwargs):
        option = super().create_option(name, value, *args, **kwargs)
        instance = getattr(value, "instance", None)
        if instance:
            option["attrs"]["data-delegation"] = instance.delegation_id
        return option


class TaskForm(forms.ModelForm):
    """Crea y asigna una tarea dentro del alcance y período disponibles."""

    class Meta:
        model = Task
        fields = ["title", "description", "goal", "due_date", "assigned_to"]
        labels = {
            "goal": "Meta trimestral",
            "assigned_to": "Responsable",
            "due_date": "Fecha de compromiso",
        }
        widgets = {
            "goal": DelegationSelect(),
            "assigned_to": DelegationSelect(),
            "description": forms.Textarea(attrs={"rows": 2}),
            "due_date": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
        }

    def __init__(self, *args, request, **kwargs):
        super().__init__(*args, **kwargs)
        goals = scoped_goals(request).filter(
            deleted_at__isnull=True,
            period__deleted_at__isnull=True,
            period__status="En curso",
            period__end_date__gte=timezone.localdate(),
            delegation__status="Activa",
        )
        active = access.get_active_delegation(request)
        if active is None:
            goals = goals.none()
        elif active != access.ALL_DELEGATIONS:
            goals = goals.filter(delegation=active)
        self.fields["goal"].queryset = goals.select_related("period", "delegation").order_by(
            "period__start_date", "delegation__name", "name",
        )
        self.fields["assigned_to"].queryset = Employee.objects.filter(
            deleted_at__isnull=True,
            user__is_active=True,
            delegation_id__in=goals.values("delegation_id"),
        ).select_related("user", "delegation").order_by(
            "delegation__name", "user__first_name", "user__last_name",
        )
        self.fields["assigned_to"].required = True
        for field in self.fields.values():
            field.widget.attrs.setdefault("class", "in")

    def clean(self):
        cleaned = super().clean()
        goal = cleaned.get("goal")
        employee = cleaned.get("assigned_to")
        due_date = cleaned.get("due_date")
        if goal and employee and employee.delegation_id != goal.delegation_id:
            self.add_error("assigned_to", "El responsable debe pertenecer a la delegación de la meta.")
        if goal and due_date and not goal.period.start_date <= due_date <= goal.period.end_date:
            self.add_error(
                "due_date",
                f"El plazo debe estar dentro del período de la meta "
                f"({goal.period.start_date:%d/%m/%Y} - {goal.period.end_date:%d/%m/%Y}).",
            )
        return cleaned


class TaskCreateView(ModalFormMixin, LoginRequiredMixin, ModulePermissionMixin, View):
    """Crea una tarea desde el portal y la vincula al Tubo de Trabajo."""

    module = "tasks"
    action = "create"

    def get(self, request):
        if not access.can_assign_tasks(request):
            raise PermissionDenied
        return self._render_form(request, TaskForm(request=request))

    def _render_form(self, request, form):
        return render(request, "portal/task_form.html", {
            "active_module": "tasks",
            "form": form,
        })

    def _invalid_form(self, request, form):
        if is_modal(request):
            return self._render_form(request, form)
        errores = "; ".join(error for values in form.errors.values() for error in values)
        messages.error(request, f"No se pudo crear el compromiso: {errores}")
        return redirect("tasks")

    @transaction.atomic
    def post(self, request):
        if not access.can_assign_tasks(request):
            raise PermissionDenied
        form = TaskForm(request.POST, request=request)
        if not form.is_valid():
            return self._invalid_form(request, form)

        goal = get_object_or_404(
            form.fields["goal"].queryset.select_for_update(),
            pk=form.cleaned_data["goal"].pk,
        )
        assigned_to = get_object_or_404(
            form.fields["assigned_to"].queryset.select_for_update(),
            pk=form.cleaned_data["assigned_to"].pk,
            delegation_id=goal.delegation_id,
        )
        task = form.save(commit=False)
        task.goal = goal
        task.assigned_to = assigned_to
        task.status = "Pendiente"
        try:
            guardar_tarea_en_tubo(task, request.user)
        except ValidationError as exc:
            form.add_error(None, exc.messages)
            return self._invalid_form(request, form)

        audit(
            request,
            "create",
            module="tasks",
            object_repr=f"Tarea {task.code}",
            detail=f"Asignada a {task.assigned_to.full_name} en {goal.delegation.name}.",
        )
        messages.success(
            request,
            f"Compromiso {task.code} creado y asignado a {task.assigned_to.full_name}.",
        )
        return redirect("tasks")


class ActivityForm(forms.ModelForm):
    """Actividad de la agenda (RF-009/RF-010).

    - Nombre y teléfono del usuario: opcionales, pero sin ellos la actividad no
      suma si el ítem es de cara al usuario (punto 2 del nuevo requerimiento).
    - La fecha no puede ser de una semana ya cerrada por plazo (punto 4) ni de
      un período cerrado (RN-013).
    """

    class Meta:
        model = Activity
        fields = ["name", "execution_date", "item", "contact_name", "contact_phone"]

    def clean_contact_phone(self):
        from portal.validators import normalize_phone

        phone = (self.cleaned_data.get("contact_phone") or "").strip()
        if not phone:
            return ""
        try:
            return normalize_phone(phone)
        except forms.ValidationError:
            raise
        except Exception:
            raise forms.ValidationError("Ingresa un teléfono válido, por ejemplo +56 9 1234 5678.")

    def clean_execution_date(self):
        from operaciones import rules
        from sgr_core.models import Period

        fecha = self.cleaned_data.get("execution_date")
        if fecha is None:
            return fecha
        error = rules.past_week_entry_error(fecha)
        if error:
            raise forms.ValidationError(error)
        cerrado = Period.objects.filter(
            deleted_at__isnull=True, status="Cerrado",
            start_date__lte=fecha, end_date__gte=fecha,
        ).first()
        if cerrado is not None:
            raise forms.ValidationError(
                f"La fecha pertenece al período cerrado «{cerrado.name}»: no se puede registrar."
            )
        return fecha


class ActivityCreateView(LoginRequiredMixin, ModulePermissionMixin, View):
    """Registra una actividad dentro de una tarea (solo POST)."""

    module = "tasks"
    action = "create"

    @transaction.atomic
    def post(self, request, task_id):
        tarea = get_object_or_404(tareas_del_alcance(request).select_for_update(), pk=task_id)
        if tarea.status == "Completada" or TubeEntry.objects.filter(source_task=tarea, status="done").exists():
            messages.error(request, "La tarea ya está cerrada.")
            return redirect("tasks")
        form = ActivityForm(request.POST)
        form.fields["item"].queryset = items_de_la_tarea(tarea)
        if form.is_valid():
            actividad = form.save(commit=False)
            actividad.task = tarea
            actividad.save()
            vincular_tubo(tarea, request.user, buscar_migracion_anterior=True)
            aviso = ""
            if actividad.item_id and actividad.item.requires_contact and not actividad.has_contact:
                aviso = " Sin nombre y teléfono del usuario no sumará puntaje: agrégalos si corresponde."
            messages.success(request, f"Actividad registrada en {tarea.code}.{aviso}")
        else:
            errores = "; ".join(e for lista in form.errors.values() for e in lista)
            messages.error(request, f"No se pudo registrar la actividad: {errores}")
        return redirect("tasks")

class EvidenceForm(forms.ModelForm):
    file = forms.ImageField(validators=[validate_image_file])

    class Meta:
        model = Evidence
        fields = ["file"]



class EvidenceCreateView(ModalFormMixin, LoginRequiredMixin, ModulePermissionMixin, View):
    """Sube una evidencia a una actividad (solo POST, multipart)."""

    module = "tasks"
    action = "create"

    @transaction.atomic
    def post(self, request, activity_id):
        task_id = Activity.alive.filter(pk=activity_id).values_list("task_id", flat=True).first()
        tarea = get_object_or_404(tareas_del_alcance(request).select_for_update(), pk=task_id)
        if not tarea.assigned_to_id or tarea.assigned_to.user_id != request.user.pk:
            raise PermissionDenied
        actividad = get_object_or_404(
            Activity.objects.select_for_update(),
            pk=activity_id,
            task_id=tarea.pk,
            deleted_at__isnull=True,
        )
        form = EvidenceForm(request.POST, request.FILES)
        if form.is_valid():
            try:
                guardar_evidencia_actividad(
                    actividad.pk, form.cleaned_data["file"], tarea.assigned_to, request.user,
                )
            except ValidationError as exc:
                messages.error(request, f"No se pudo subir la evidencia: {'; '.join(exc.messages)}")
            else:
                messages.success(request, f"Evidencia guardada en {tarea.code}.")
        else:
            errores = "; ".join(e for lista in form.errors.values() for e in lista)
            messages.error(request, f"No se pudo subir la evidencia: {errores}")
        return redirect("tasks")


class EvidenceValidateView(ModalFormMixin, LoginRequiredMixin, ModulePermissionMixin, View):
    """Revisa una evidencia: aprobar, rechazar o pedir corrección (solo POST).

    RF-013 / CA-02: la decisión registra verificador, fecha, resultado y
    observación (obligatoria al rechazar o pedir corrección). Solo una
    evidencia aprobada hace que la actividad sume. Nadie revisa la
    evidencia de una tarea asignada a sí mismo (segregación de funciones).
    """

    module = "tasks"
    action = "view"

    @transaction.atomic
    def post(self, request, evidence_id):
        from operaciones.models import ReviewStatus

        if not access.can_review_activities(request.user):
            raise PermissionDenied
        evidencia = get_object_or_404(
            Evidence.alive.select_for_update().select_related(
                "activity__task__assigned_to__user", "submitted_by__user",
            ),
            pk=evidence_id,
            activity__deleted_at__isnull=True,
            activity__task__in=tareas_del_alcance(request),
        )
        if (not access.can_access_letters(request.user) and TubeEntry.alive.filter(
            source_task_id=evidencia.activity.task_id, channel=TubeEntry.Channel.LETTERS,
        ).exists()):
            raise PermissionDenied
        actividad = Activity.objects.select_for_update().get(pk=evidencia.activity_id)
        if evidencia.review_status != ReviewStatus.PENDING or actividad.evidences.filter(
            deleted_at__isnull=True, is_validated=True,
        ).exists():
            messages.info(request, "La revisión de esta actividad ya está registrada.")
            return redirect("tasks")
        codigo = evidencia.activity.task.code
        asignado = evidencia.activity.task.assigned_to
        if ((asignado and asignado.user_id == request.user.pk) or
                (evidencia.submitted_by_id and evidencia.submitted_by.user_id == request.user.pk)):
            messages.error(request, "No puedes revisar la evidencia de una tarea asignada a ti.")
            return redirect("tasks")

        decision = request.POST.get("decision") or ReviewStatus.APPROVED
        notes = " ".join((request.POST.get("notes") or "").split())[:500]
        if decision not in (ReviewStatus.APPROVED, ReviewStatus.REJECTED, ReviewStatus.CORRECTION):
            messages.error(request, "Decisión de revisión no válida.")
            return redirect("tasks")
        if decision != ReviewStatus.APPROVED and len(notes) < 5:
            messages.error(request, "Indica la observación para el funcionario (al menos 5 caracteres).")
            return redirect("tasks")

        if decision == ReviewStatus.APPROVED:
            if (not evidencia.file or not evidencia.file.name.lower().endswith((".jpg", ".jpeg", ".png"))
                    or request.POST.get("code", "").strip().upper() != actividad.code):
                messages.error(request, "Revisa la foto e ingresa el código de la actividad.")
                return redirect("tasks")
            dia = timezone.localdate()
            periodo = periodo_vigente(dia, lock=True)
            if not periodo or periodo.status != "En curso":
                messages.error(request, "Se requiere un período abierto para aprobar.")
                return redirect("tasks")
            actividad.approved_period = periodo
            actividad.approved_on = dia
            actividad.credited_employee = evidencia.submitted_by or asignado
            actividad.status = Activity.Status.DONE
        else:
            actividad.status = Activity.Status.IN_PROGRESS
            if asignado:
                Notice.objects.create(recipient=asignado.user, title=f"Revisar evidencia {actividad.code}",
                                      text=notes, url=reverse("tasks"), created_by=request.user)
        actividad.save()
        evidencia.review_status = decision
        evidencia.review_notes = notes
        evidencia.is_validated = decision == ReviewStatus.APPROVED
        evidencia.validated_by = request.user
        evidencia.validated_at = timezone.now()
        evidencia.save(update_fields=[
            "is_validated", "validated_by", "validated_at", "review_status", "review_notes", "updated_at",
        ])
        etiqueta = evidencia.get_review_status_display()
        audit(
            request, "validate", module="tasks",
            object_repr=f"Evidencia de {codigo}",
            detail=f"{etiqueta} por {request.user}" + (f" · {notes}" if notes else ""),
        )
        if evidencia.is_validated:
            messages.success(request, f"Evidencia de {codigo} validada.")
        else:
            messages.success(request, f"Evidencia de {codigo}: {etiqueta.lower()}. El funcionario verá tu observación.")
        return redirect("tasks")


class KanbanView(LoginRequiredMixin, ModulePermissionMixin, TemplateView):
    """Kanban de solo lectura: agrupa tareas por estado (Pendiente / En Progreso / Completada).

    Reusa tareas_del_alcance(request) para el filtrado de acceso/scoping.
    Soporta parámetros GET opcionales:
      - goal: ID de InstitutionalGoal para filtrar por meta institucional.
      - assigned_to: ID numérico de Employee o 'unassigned' para assigned_to__isnull=True.
    """

    template_name = "portal/kanban.html"
    module = "tasks"
    action = "view"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        info = access.get_access(self.request)

        # Filtrar por parámetros GET (siempre sobre el base de tareas_del_alcance)
        goal_id = self.request.GET.get("goal")
        assigned_to = self.request.GET.get("assigned_to")

        visible_tasks = operational_records(self.request)["tasks"]

        # Filtrar por meta institucional (solo si goal es un número entero válido)
        if goal_id and goal_id.isdigit():
            tareas_qs = (
                visible_tasks
                .filter(goal_id=goal_id)
                .select_related("goal", "assigned_to__user")
                .prefetch_related(
                    Prefetch(
                        "activities",
                        queryset=Activity.objects.filter(deleted_at__isnull=True)
                        .prefetch_related(
                            Prefetch(
                                "evidences",
                                queryset=Evidence.objects.filter(deleted_at__isnull=True),
                            )
                        ),
                    ),
                )
                .order_by("due_date", "pk")
            )
        else:
            # Sin goal: base sin filtrar por meta
            tareas_qs = (
                visible_tasks
                .select_related("goal", "assigned_to__user")
                .prefetch_related(
                    Prefetch(
                        "activities",
                        queryset=Activity.objects.filter(deleted_at__isnull=True)
                        .prefetch_related(
                            Prefetch(
                                "evidences",
                                queryset=Evidence.objects.filter(deleted_at__isnull=True),
                            )
                        ),
                    ),
                )
                .order_by("due_date", "pk")
            )

        # Filtrar por responsable (assigned_to)
        if assigned_to and assigned_to != "unassigned" and assigned_to.isdigit():
            tareas_qs = tareas_qs.filter(assigned_to_id=assigned_to)
        elif assigned_to == "unassigned":
            tareas_qs = tareas_qs.filter(assigned_to__isnull=True)

        columnas = {
            "Pendiente": [],
            "En Progreso": [],
            "Completada": [],
        }

        hoy = timezone.localdate()
        for tarea in tareas_qs:
            estado = tarea.status
            if estado not in columnas:
                columnas[estado] = []

            actividades = list(tarea.activities.all())
            total_actividades = len(actividades)
            evidencias_validadas = sum(
                1
                for act in actividades
                for ev in act.evidences.all()
                if ev.is_validated
            )

            vencida = (
                tarea.due_date < hoy
                and estado not in ("Completada",)
            )

            columnas[estado].append(
                {
                    "tarea": tarea,
                    "vencida": vencida,
                    "total_actividades": total_actividades,
                    "evidencias_validadas": evidencias_validadas,
                }
            )

        # Opciones de filtro acotadas al alcance (metas y responsables de las tareas visibles)
        active = access.get_active_delegation(self.request)
        goals_choices = (
            InstitutionalGoal.objects.filter(deleted_at__isnull=True)
            .filter(tasks__in=visible_tasks)
            .distinct()
            .order_by("name")
        )
        if active is not None and active != access.ALL_DELEGATIONS:
            goals_choices = goals_choices.filter(delegation_id=active.pk)

        employees_choices = (
            Employee.objects.filter(deleted_at__isnull=True, user__is_active=True)
            .filter(assigned_tasks__in=visible_tasks)
            .distinct()
            .order_by("user__first_name", "user__last_name")
        )
        if active is not None and active != access.ALL_DELEGATIONS:
            employees_choices = employees_choices.filter(delegation_id=active.pk)

        # Validar que los valores activos sean realmente válidos para el contexto
        goal_active = None
        if goal_id and goal_id.isdigit():
            if goals_choices.filter(pk=goal_id).exists():
                goal_active = goal_id

        assigned_to_active = None
        if assigned_to == "unassigned":
            assigned_to_active = "unassigned"
        elif assigned_to and assigned_to.isdigit():
            if employees_choices.filter(pk=assigned_to).exists():
                assigned_to_active = assigned_to

        view_mode = self.request.GET.get("view", "kanban")
        if view_mode not in ("kanban", "tabla"):
            view_mode = "kanban"
        total_tareas = sum(len(items) for items in columnas.values())

        context.update(
            {
                "active_module": "tasks",
                "module_label": MODULE_LABELS["tasks"],
                "module_icon": MODULE_ICONS["tasks"],
                "columnas": columnas,
                # Contexto para el formulario de filtrado
                "goal_active": goal_active,
                "assigned_to_active": assigned_to_active,
                "goals_choices": goals_choices,
                "employees_choices": employees_choices,
                "view_mode": view_mode,
                "total_tareas": total_tareas,
                "can_edit_tasks": info.can("tasks", "edit"),
            }
        )
        return context


class TaskStatusChangeView(LoginRequiredMixin, ModulePermissionMixin, View):
    """Cambia el estado de una tarea mediante POST (solo Kanban).

    Requiere permiso tasks.edit. Respeta tareas_del_alcance(request)
    (deleted_at__isnull=True, scoping por delegación/rol y own_records).
    """

    module = "tasks"
    action = "edit"

    def post(self, request, task_id):
        tarea = get_object_or_404(tareas_del_alcance(request), pk=task_id)

        validos = dict(Task._meta.get_field("status").choices)
        status = request.POST.get("status", "").strip()
        if status not in validos:
            # Estado inválido: no alterar la BD, redirigir limpio.
            return self._redirect_kanban(request)

        tarea.status = status
        tarea.save()

        return self._redirect_kanban(request)

    def _redirect_kanban(self, request):
        """Redirige al Kanban preservando los filtros goal y assigned_to."""
        params = {}
        for key in ("goal", "assigned_to", "view"):
            valor = request.GET.get(key) or request.POST.get(key)
            if valor:
                params[key] = valor
        url = reverse("kanban_tasks")
        if params:
            url = f"{url}?{urlencode(params)}"
        return redirect(url)


class OrganigramView(LoginRequiredMixin, ModulePermissionMixin, TemplateView):
    """Vista de solo lectura del organigrama de empleados por delegación y cargo.

    Requiere permiso users.view. Agrupa empleados por delegación activa y posición.
    """

    module = "users"
    action = "view"
    template_name = "portal/organigrama.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        info = access.get_access(self.request)
        active = access.get_active_delegation(self.request)
        role = info.role

        # Base de empleados visibles (sin borrados lógicos y con cuenta activa)
        qs = Employee.objects.filter(
            deleted_at__isnull=True, user__is_active=True
        ).select_related("user", "delegation", "position", "role")

        # Scoping por delegación activa
        if active is not None and active != access.ALL_DELEGATIONS:
            qs = qs.filter(delegation_id=active.pk)

        # Scoping por rol own_records: solo el propio empleado
        if role is not None and role.scope == "own_records":
            qs = qs.filter(user_id=self.request.user.pk)

        # Filtro GET opcional 'delegation' (solo cuando la delegación activa es ALL)
        delegation_filter = self.request.GET.get("delegation")
        if delegation_filter and active == access.ALL_DELEGATIONS:
            try:
                delegation_filter_int = int(delegation_filter)
                qs = qs.filter(delegation_id=delegation_filter_int)
            except (ValueError, TypeError):
                pass

        # Agrupación: delegación -> cargo -> funcionarios (el cargo CAR01,
        # Delegado, queda primero por el orden de código).
        #
        # Se usan dict normales, NO defaultdict: en la plantilla,
        # ``posiciones.items`` primero intenta ``posiciones["items"]`` y un
        # defaultdict "responde" creando una lista vacía, así que el
        # organigrama se dibujaba sin funcionarios.
        organigrama = {}
        for emp in qs.order_by(
            "delegation__code",
            "position__code",
            "user__first_name",
            "user__last_name",
        ):
            de_key = (
                f"{emp.delegation.code} · {emp.delegation.name}"
                if emp.delegation else "Sin delegación"
            )
            pos_key = emp.position.name if emp.position else "Sin cargo asignado"
            organigrama.setdefault(de_key, {}).setdefault(pos_key, []).append(
                {
                    "employee": emp,
                    "full_name": emp.user.get_full_name() or emp.user.username,
                    "rank": emp.role.rank if emp.role else 0,
                    "scope": emp.role.scope if emp.role else "—",
                    "role_name": emp.role.name if emp.role else "Sin rol",
                }
            )

        context.update(
            {
                "active_module": "users",
                "module_label": MODULE_LABELS["users"],
                "module_icon": MODULE_ICONS["users"],
                "organigrama": organigrama,
                "all_delegations": Delegation.objects.filter(
                    status="Activa", deleted_at__isnull=True
                ).order_by("code"),
                "sgr_can_view_users": info.can("users", "view"),
            }
        )
        return context


class PendingTransferView(LoginRequiredMixin, ModulePermissionMixin, TemplateView):
    """Previsualización en solo lectura de tareas pendientes a traspasar trimestralmente.

    Requiere permiso tasks.view. Muestra tareas con status Pendiente o En Progreso
    cuya meta pertenece a un período Cerrado, dentro del alcance del usuario.
    No ejecuta mutaciones ni formularios POST.
    """

    module = "tasks"
    action = "view"
    template_name = "portal/pending_transfer.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        info = access.get_access(self.request)

        # Parte de tareas_del_alcance (respeta deleted_at__isnull=True y scoping por
        # delegación activa y rol/own_records)
        qs = tareas_del_alcance(self.request)
        active = access.get_active_delegation(self.request)
        if active not in (None, access.ALL_DELEGATIONS):
            qs = qs.filter(goal__delegation=active)

        # Solo tareas no completadas, con meta y período válidos y período cerrado
        qs = (
            qs.filter(status__in=["Pendiente", "En Progreso"])
            .filter(goal__deleted_at__isnull=True)
            .filter(goal__period__deleted_at__isnull=True)
            .filter(goal__period__status="Cerrado", tube_entry__carried_to_period__isnull=True)
            .select_related(
                "goal",
                "goal__period",
                "goal__delegation",
                "assigned_to",
                "assigned_to__user",
            )
            .prefetch_related(
                Prefetch(
                    "activities",
                    queryset=Activity.objects.filter(deleted_at__isnull=True)
                    .prefetch_related(
                        Prefetch(
                            "evidences",
                            queryset=Evidence.objects.filter(deleted_at__isnull=True),
                        )
                    ),
                )
            )
            .order_by("goal__delegation__code", "goal__name", "due_date", "pk")
        )

        total_pendientes = qs.count()
        pendientes_count = qs.filter(status="Pendiente").count()
        en_progreso_count = qs.filter(status="En Progreso").count()

        context.update(
            {
                "active_module": "tasks",
                "module_label": MODULE_LABELS["tasks"],
                "module_icon": MODULE_ICONS["tasks"],
                "pending_tasks": qs,
                "total_pendientes": total_pendientes,
                "pendientes_count": pendientes_count,
                "en_progreso_count": en_progreso_count,
                "sgr_can_view_tasks": info.can("tasks", "view"),
                "sgr_can_edit_tasks": info.can("tasks", "edit"),
                "destination_goals": InstitutionalGoal.objects.filter(
                    deleted_at__isnull=True,
                    period__deleted_at__isnull=True,
                    period__status="En curso",
                ).order_by("delegation__code", "name"),
            }
        )
        return context


class PendingTransferExecuteView(LoginRequiredMixin, ModulePermissionMixin, View):
    """Ejecuta el traspaso de una tarea pendiente a una nueva meta institucional.

    Requiere permiso tasks.edit. Conserva la tarea y su fecha de compromiso.
    """

    module = "tasks"
    action = "edit"

    def post(self, request, task_id):
        from operaciones.periodos import tubos_del_periodo, traspasar_tubo

        tarea = get_object_or_404(tareas_del_alcance(request), pk=task_id, tube_entry__carried_to_period__isnull=True)
        if (not access.can_access_letters(request.user) and
                getattr(getattr(tarea, "tube_entry", None), "channel", None) == TubeEntry.Channel.LETTERS):
            raise PermissionDenied

        # Validar estado origen
        if tarea.status not in ("Pendiente", "En Progreso"):
            messages.error(
                request, f"La tarea '{tarea.title}' no está en estado traspasable."
            )
            return redirect("pending_transfer")

        # Validar que la meta origen pertenece a un período cerrado
        if (
            not tarea.goal
            or tarea.goal.deleted_at is not None
            or tarea.goal.period.deleted_at is not None
            or tarea.goal.period.status != "Cerrado"
        ):
            messages.error(
                request,
                "La tarea origen debe pertenecer a una meta de un período cerrado.",
            )
            return redirect("pending_transfer")

        # Leer y validar meta destino
        goal_id = request.POST.get("goal_id", "").strip()
        if not goal_id or not goal_id.isdigit():
            messages.error(request, "Debe seleccionar una meta destino válida.")
            return redirect("pending_transfer")

        try:
            target_goal = InstitutionalGoal.objects.get(
                pk=int(goal_id),
                deleted_at__isnull=True,
                period__deleted_at__isnull=True,
                period__status="En curso",
            )
        except InstitutionalGoal.DoesNotExist:
            messages.error(
                request,
                "La meta destino no existe, no está activa o no pertenece a un período en curso.",
            )
            return redirect("pending_transfer")

        # Validar que la meta destino sea de la misma delegación de la meta origen
        if target_goal.delegation_id != tarea.goal.delegation_id:
            messages.error(
                request,
                "La meta destino debe pertenecer a la misma delegación de la tarea origen.",
            )
            return redirect("pending_transfer")

        # Validar alcance de delegación del usuario
        active = access.get_active_delegation(request)
        if active is not None and active != access.ALL_DELEGATIONS:
            if target_goal.delegation_id != active.pk:
                messages.error(
                    request,
                    "No tiene alcance sobre la delegación de la meta destino.",
                )
                return redirect("pending_transfer")

        if target_goal.period.start_date <= tarea.goal.period.end_date:
            messages.error(request, "El período de destino debe ser posterior al de origen.")
            return redirect("pending_transfer")
        try:
            with transaction.atomic():
                from operaciones.tareas_tubos import vincular_tubo

                entrada, _ = vincular_tubo(tarea, request.user, buscar_migracion_anterior=True)
                entrada = TubeEntry.alive.select_for_update().filter(
                    tubos_del_periodo(tarea.goal.period), pk=entrada.pk,
                    delegation_id=tarea.goal.delegation_id,
                    status__in=("received", "pending", "in_progress"),
                ).first()
                if entrada is None:
                    messages.info(request, "La tarea ya fue traspasada o cerrada.")
                    return redirect("pending_transfer")
                traspasar_tubo(entrada, tarea.goal.period, target_goal.period, request.user)
        except (ValidationError, RuntimeError):
            messages.error(request, "No se pudo traspasar la tarea. Intente nuevamente.")
            return redirect("pending_transfer")

        messages.success(request, f"Tarea {tarea.code} traspasada a {target_goal.period.name}.")
        return redirect("pending_transfer")


class TaskReassignView(LoginRequiredMixin, ModulePermissionMixin, View):
    """Reasigna una tarea a otro funcionario de la delegación (HU-15).

    Conserva responsable anterior, nuevo responsable, autor (auditoría), fecha
    y motivo en ``TaskReassignment``. Solo POST; requiere ``tasks.edit``.
    """

    module = "tasks"
    action = "edit"

    @transaction.atomic
    def post(self, request, task_id):
        from operaciones.models import TaskReassignment

        tarea = get_object_or_404(
            tareas_del_alcance(request).select_for_update(), pk=task_id,
        )
        if (not access.can_access_letters(request.user) and
                getattr(getattr(tarea, "tube_entry", None), "channel", None) == TubeEntry.Channel.LETTERS):
            raise PermissionDenied
        motivo = request.POST.get("reason", "")
        notas = " ".join((request.POST.get("notes") or "").split())[:500]
        pk = request.POST.get("employee", "")
        nuevo = None
        if pk.isdigit():
            nuevo = Employee.objects.filter(
                pk=int(pk), deleted_at__isnull=True, user__is_active=True,
                delegation_id=tarea.goal.delegation_id,
            ).select_related("user").first()
        motivos = dict(TaskReassignment._meta.get_field("reason").choices)
        if nuevo is None:
            messages.error(request, "Elige un funcionario activo de la delegación de la tarea.")
        elif nuevo.pk == tarea.assigned_to_id:
            messages.info(request, f"{nuevo.full_name} ya es el responsable de {tarea.code}.")
        elif motivo not in motivos:
            messages.error(request, "Indica el motivo de la reasignación.")
        else:
            anterior = tarea.assigned_to
            with transaction.atomic():
                if anterior is not None:
                    TaskReassignment.objects.create(
                        task=tarea, original_employee=anterior, reassigned_employee=nuevo,
                        reason=motivo, reassigned_at=timezone.now(), notes=notas or None,
                    )
                tarea.assigned_to = nuevo
                tarea.save(update_fields=["assigned_to", "updated_at"])
                TubeEntry.objects.filter(source_task=tarea).update(responsible=nuevo)
            audit(
                request, "edit", module="tasks", object_repr=f"Tarea {tarea.code}",
                detail=(f"Reasignada {anterior.full_name if anterior else 'sin responsable'} → "
                        f"{nuevo.full_name} ({motivos[motivo]}){': ' + notas if notas else ''}"),
            )
            messages.success(request, f"{tarea.code} reasignada a {nuevo.full_name}.")
        return redirect("tasks")
