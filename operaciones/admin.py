from django import forms
from django.contrib import admin
from django.core.exceptions import PermissionDenied
from .models import (
    Task, Activity, Evidence, Employee, TaskReassignment, Benefit,
    EmployeeDayOff, EmployeeFeedback, TubeEntry,
)

from portal.access import AdminScopedMixin, can_access_letters
from .tareas_tubos import guardar_tarea_en_tubo, vincular_tubo



#Admin Pro: Inlines ----------
class EvidenceInline(admin.TabularInline):
    model = Evidence
    extra = 0
    fields = ('image_url', 'file', 'is_validated', 'created_at')
    readonly_fields = ('image_url', 'file', 'is_validated', 'created_at')
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False


class ActivityInline(admin.TabularInline):
    model = Activity
    extra = 0
    fields = ('name', 'execution_date')

    def has_add_permission(self, request, obj):
        return (obj is None or obj.status != "Completada") and super().has_add_permission(request, obj)


#Admin Pro: validación con clean() ----------
class TaskForm(forms.ModelForm):
    class Meta:
        model = Task
        fields = "__all__"

    def clean(self):
        cleaned_data = super().clean()
        goal = cleaned_data.get("goal")
        responsible = cleaned_data.get("assigned_to")
        if goal and responsible and responsible.delegation_id != goal.delegation_id:
            self.add_error("assigned_to", "El responsable debe pertenecer a la delegación de la meta.")
        due_date = cleaned_data.get("due_date")
        if goal and due_date:
            period = goal.period
            if not (period.start_date <= due_date <= period.end_date):
                raise forms.ValidationError(
                    f"El plazo debe estar dentro del período de la meta "
                    f"({period.start_date:%d/%m/%Y} - {period.end_date:%d/%m/%Y})."
                )
        return cleaned_data


@admin.register(Employee)
class EmployeeAdmin(AdminScopedMixin, admin.ModelAdmin):
    list_display = ('user', 'rut', 'delegation', 'role', 'position')
    list_filter = ('delegation', 'role', 'position')
    search_fields = ('rut', 'user__username', 'user__first_name', 'user__last_name', 'address')
    list_select_related = ('user', 'delegation')
    ordering = ('user__username',)
    readonly_fields = ('created_at', 'updated_at')

    def save_model(self, request, obj, form, change):
        if not request.user.is_superuser and obj.user_id:
            from django.contrib.auth.models import User
            target = obj.user if hasattr(obj, "user") else None
            if target is None:
                target = User.objects.filter(pk=obj.user_id).first()
            if target is not None and target.is_superuser:
                raise PermissionDenied("No puedes modificar un funcionario de superusuario.")
        super().save_model(request, obj, form, change)

    def has_delete_permission(self, request, obj=None):
        if request.user.is_superuser:
            return super().has_delete_permission(request, obj)
        if obj is not None and getattr(getattr(obj, "user", None), "is_superuser", False):
            return False
        return super().has_delete_permission(request, obj)


@admin.register(Task)
class TaskAdmin(AdminScopedMixin, admin.ModelAdmin):
    form = TaskForm
    list_display = ('title', 'goal', 'due_date', 'status', 'assigned_to')
    list_filter = ('status', 'assigned_to')
    search_fields = ('title',)
    list_select_related = ('goal', 'goal__delegation', 'assigned_to')
    ordering = ('due_date',)
    readonly_fields = ('created_at', 'updated_at')
    inlines = [ActivityInline]

    def get_readonly_fields(self, request, obj=None):
        return (*self.readonly_fields, 'status')

    def save_model(self, request, obj, form, change):
        if change:
            super().save_model(request, obj, form, change)
            entry, _ = vincular_tubo(obj, request.user, buscar_migracion_anterior=True)
            if entry.channel != TubeEntry.Channel.LETTERS:
                entry.title = obj.title
            entry.due_date, entry.responsible = obj.due_date, obj.assigned_to
            entry.save(update_fields=["title", "due_date", "responsible", "updated_at"])
        else:
            guardar_tarea_en_tubo(obj, request.user)


@admin.register(Activity)
class ActivityAdmin(AdminScopedMixin, admin.ModelAdmin):
    list_display = ('name', 'task', 'execution_date')
    list_filter = ('execution_date',)
    search_fields = ('name', 'task__title')
    list_select_related = ('task',)
    ordering = ('-execution_date',)
    readonly_fields = ('created_at', 'updated_at')
    inlines = [EvidenceInline]

    def save_model(self, request, obj, form, change):
        task = Task.alive.select_for_update().get(pk=obj.task_id)
        if task.status == "Completada":
            raise PermissionDenied("La tarea ya está cerrada.")
        super().save_model(request, obj, form, change)
        vincular_tubo(obj.task, request.user, buscar_migracion_anterior=True)


@admin.register(Evidence)
class EvidenceAdmin(AdminScopedMixin, admin.ModelAdmin):
    list_display = ('activity', 'is_validated', 'created_at')
    list_filter = ('is_validated', 'created_at')
    search_fields = ('activity__name',)
    list_select_related = ('activity',)
    ordering = ('-created_at',)
    readonly_fields = ('created_at', 'updated_at')
    def has_change_permission(self, request, obj=None):
        return False

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(TaskReassignment)
class TaskReassignmentAdmin(AdminScopedMixin, admin.ModelAdmin):
    list_display = ('task', 'original_employee', 'reassigned_employee', 'reason', 'reassigned_at')
    list_filter = ('reason',)
    search_fields = ('task__title', 'original_employee__rut', 'reassigned_employee__rut')
    list_select_related = ('task', 'original_employee', 'reassigned_employee')
    ordering = ('-reassigned_at',)
    readonly_fields = ('created_at', 'updated_at')


@admin.register(Benefit)
class BenefitAdmin(AdminScopedMixin, admin.ModelAdmin):
    list_display = ('employee', 'benefit_type', 'delivery_area', 'delivered_at', 'delivered')
    list_filter = ('benefit_type', 'delivered', 'delivery_area')
    search_fields = ('employee__rut', 'employee__user__username')
    list_select_related = ('employee', 'employee__user', 'delivery_area')
    ordering = ('-delivered_at',)
    readonly_fields = ('created_at', 'updated_at')


@admin.register(EmployeeDayOff)
class EmployeeDayOffAdmin(admin.ModelAdmin):
    list_display = ('employee', 'kind', 'start_date', 'end_date', 'business_days')
    list_filter = ('kind',)
    search_fields = ('employee__user__username', 'employee__user__first_name', 'employee__user__last_name')
    list_select_related = ('employee__user',)
    ordering = ('-start_date',)
    readonly_fields = ('created_at', 'updated_at')


@admin.register(EmployeeFeedback)
class EmployeeFeedbackAdmin(admin.ModelAdmin):
    list_display = ('employee', 'kind', 'date', 'description', 'registered_by')
    list_filter = ('kind',)
    search_fields = ('employee__user__username', 'employee__user__first_name', 'employee__user__last_name', 'description')
    list_select_related = ('employee__user', 'registered_by')
    ordering = ('-date',)
    readonly_fields = ('created_at', 'updated_at')


@admin.register(TubeEntry)
class TubeEntryAdmin(admin.ModelAdmin):
    list_display = ('code', 'title', 'channel', 'delegation', 'responsible', 'status', 'request_date')
    list_filter = ('status', 'delegation', 'origin')
    search_fields = ('title', 'requester', 'letter_number', 'verification_code')
    list_select_related = ('delegation', 'responsible__user')
    ordering = ('-request_date',)
    readonly_fields = ('channel', 'verification_code', 'created_at', 'updated_at')

    def get_queryset(self, request):
        from django.db.models import Q
        from portal.tubes_views import letters_tubos_del_alcance, tubos_del_alcance

        visible = Q(pk__in=tubos_del_alcance(request))
        if can_access_letters(request.user):
            visible |= Q(pk__in=letters_tubos_del_alcance(request))
        return super().get_queryset(request).filter(visible)

    def save_model(self, request, obj, form, change):
        from portal.tubes_views import tube_delegations

        if (obj.delegation_id not in {d.pk for d in tube_delegations(request.user)}
                or obj.channel == TubeEntry.Channel.LETTERS and not can_access_letters(request.user)
                or obj.responsible_id and obj.responsible.delegation_id != obj.delegation_id):
            raise PermissionDenied
        super().save_model(request, obj, form, change)

    def get_readonly_fields(self, request, obj=None):
        if obj and obj.source_task_id:
            return (*self.readonly_fields, 'title', 'due_date', 'responsible', 'status', 'completed_at', 'proof_image')
        return self.readonly_fields
