from django import forms
from django.contrib import admin
from .models import (
    AttentionSubtype,
    AttentionType,
    Delegation,
    Period,
    Position,
    PositionItemGoal,
    InstitutionalGoal,
    Achievement,
    MeasurementItem,
    ProjectItem,
    Role,
    RolePermission,
    CommunityOrganization,
)


#: Bloque 2A: el código (DEL01, ROL01, ITM001, TAT01, SAT001) lo asigna el
#: modelo al guardar (``AutoCodeMixin``), así que en el admin es de solo lectura.
AUTO_CODE_READONLY = ('code', 'created_at', 'updated_at')


# ---------- Admin Pro: validación con clean() ----------
class PeriodForm(forms.ModelForm):
    class Meta:
        model = Period
        fields = "__all__"

    def clean(self):
        cleaned_data = super().clean()
        start = cleaned_data.get("start_date")
        end = cleaned_data.get("end_date")
        if start and end and end < start:
            raise forms.ValidationError(
                "La fecha de término no puede ser anterior a la fecha de inicio."
            )
        return cleaned_data


@admin.register(Delegation)
class DelegationAdmin(admin.ModelAdmin):
    list_display = ('code', 'name', 'commune', 'status', 'color', 'created_at', 'updated_at')
    list_editable = ('color', 'status')
    list_filter = ('status', 'commune')
    search_fields = ('name', 'code', 'commune')
    ordering = ('code', 'name')
    readonly_fields = AUTO_CODE_READONLY


class RolePermissionInline(admin.TabularInline):
    model = RolePermission
    extra = 0
    fields = ('module', 'action')


@admin.register(Role)
class RoleAdmin(admin.ModelAdmin):
    list_display = ('code', 'name', 'scope', 'status', 'is_system')
    list_filter = ('scope', 'status', 'is_system')
    search_fields = ('name', 'code')
    ordering = ('code',)
    readonly_fields = AUTO_CODE_READONLY
    inlines = [RolePermissionInline]


@admin.register(Period)
class PeriodAdmin(admin.ModelAdmin):
    form = PeriodForm
    list_display = ('name', 'quarter', 'start_date', 'end_date', 'status')
    list_filter = ('status', 'quarter')
    search_fields = ('name',)
    ordering = ('-start_date',)
    readonly_fields = ('status', 'created_at', 'updated_at')

    def has_change_permission(self, request, obj=None):
        return super().has_change_permission(request, obj) and (obj is None or obj.status != "Cerrado")

    def has_delete_permission(self, request, obj=None):
        return obj is not None and obj.status != "Cerrado" and super().has_delete_permission(request, obj)


class ClosedGoalAdminMixin:
    def _locked(self, obj):
        goal = getattr(obj, "goal", obj)
        return goal.deleted_at is not None or goal.period.status == "Cerrado"

    def has_change_permission(self, request, obj=None):
        return super().has_change_permission(request, obj) and (obj is None or not self._locked(obj))

    def has_delete_permission(self, request, obj=None):
        return obj is not None and not self._locked(obj) and super().has_delete_permission(request, obj)

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == "period":
            kwargs["queryset"] = Period.alive.exclude(status="Cerrado")
        if db_field.name == "goal":
            kwargs["queryset"] = InstitutionalGoal.alive.exclude(period__status="Cerrado")
        return super().formfield_for_foreignkey(db_field, request, **kwargs)


@admin.register(InstitutionalGoal)
class InstitutionalGoalAdmin(ClosedGoalAdminMixin, admin.ModelAdmin):
    list_display = ('name', 'delegation', 'weight', 'period')
    list_filter = ('period', 'delegation')
    search_fields = ('name',)
    # list_select_related optimiza la BD al traer las FK de una sola vez 
    list_select_related = ('delegation', 'period')
    ordering = ('-period__start_date', 'name')
    readonly_fields = ('created_at', 'updated_at')

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Achievement)
class AchievementAdmin(ClosedGoalAdminMixin, admin.ModelAdmin):
    list_display = ('goal', 'percentage', 'updated_at')
    list_filter = ('goal__delegation',)
    list_select_related = ('goal',)
    ordering = ('-updated_at',)
    readonly_fields = ('created_at', 'updated_at')


@admin.register(MeasurementItem)
class MeasurementItemAdmin(ClosedGoalAdminMixin, admin.ModelAdmin):
    list_display = ('name', 'goal', 'unit_of_measure', 'baseline', 'target_value')
    list_filter = ('goal__delegation',)
    search_fields = ('name',)
    list_select_related = ('goal',)
    ordering = ('name',)
    readonly_fields = ('created_at', 'updated_at')


@admin.register(ProjectItem)
class ProjectItemAdmin(admin.ModelAdmin):
    list_display = ('code', 'name', 'status')
    list_filter = ('status',)
    search_fields = ('code', 'name')
    ordering = ('code',)
    readonly_fields = AUTO_CODE_READONLY


@admin.register(AttentionType)
class AttentionTypeAdmin(admin.ModelAdmin):
    list_display = ('code', 'name', 'status')
    list_filter = ('status',)
    search_fields = ('code', 'name')
    ordering = ('code',)
    readonly_fields = AUTO_CODE_READONLY


@admin.register(AttentionSubtype)
class AttentionSubtypeAdmin(admin.ModelAdmin):
    list_display = ('code', 'name', 'attention_type', 'status')
    list_filter = ('status', 'attention_type')
    search_fields = ('code', 'name')
    list_select_related = ('attention_type',)
    ordering = ('code',)
    readonly_fields = AUTO_CODE_READONLY


@admin.register(Position)
class PositionAdmin(admin.ModelAdmin):
    list_display = ('code', 'name', 'is_evaluated', 'status')
    list_filter = ('status', 'is_evaluated')
    search_fields = ('code', 'name')
    ordering = ('code',)
    readonly_fields = ('created_at', 'updated_at')


@admin.register(PositionItemGoal)
class PositionItemGoalAdmin(ClosedGoalAdminMixin, admin.ModelAdmin):
    list_display = ('position', 'item', 'period', 'weight', 'target_value')
    list_filter = ('position', 'period')
    search_fields = ('position__name', 'item__name')
    list_select_related = ('position', 'item', 'period')
    ordering = ('position__code', 'item__code')
    readonly_fields = ('created_at', 'updated_at')


@admin.register(CommunityOrganization)
class CommunityOrganizationAdmin(admin.ModelAdmin):
    list_display = ('name', 'category', 'delegation', 'active_members', 'verified', 'status')
    list_filter = ('category', 'delegation', 'verified', 'status')
    search_fields = ('name', 'registry_number', 'legal_address')
    list_select_related = ('delegation',)
    ordering = ('name',)
    readonly_fields = ('created_at', 'updated_at')
