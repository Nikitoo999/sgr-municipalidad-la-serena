"""Vistas de la API móvil (JSON) para compromisos, evidencias y cierre."""

import json
import re
from pathlib import PurePath

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import Case, Count, Exists, IntegerField, OuterRef, Q, Value, When
from django.http import JsonResponse
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_exempt
from django.views.generic import View
from django.utils import timezone

from portal.access import get_access
from portal.alerts import notices_for
from portal.api.files import evidence_storage_name, protected_file_response
from portal.api.policies import can_read_task_evidence, can_submit_task_evidence, mobile_tube_scope
from portal.tubes_views import locked_tube, selected_tube_delegation, task_activities, tube_delegations
from portal.agenda_views import ActivityForm, items_de_la_tarea, tareas_del_alcance
from operaciones.tareas_tubos import vincular_tubo
from portal.period_context import active_period, available_periods, operational_records, requested_period
from operaciones.periodos import TUBO_ABIERTO, tubos_visibles_en
from portal.api.serializers import AGENDA_STATUSES, serialize_agenda_task, serialize_entry
from operaciones.models import Activity, Evidence, ReviewStatus, Task, TubeEntry
from operaciones.tareas_tubos import EvidenceSubmissionConflict, guardar_evidencia_actividad
from portal.validators import validate_image_file


def _json(data, status=200):
    return JsonResponse(data, status=status, content_type="application/json")


def _err(message, code="error", errors=None, status=400):
    payload = {"ok": False, "code": code, "message": message}
    if errors:
        payload["errors"] = errors
    return _json(payload, status=status)


def _ok(data=None, message=None):
    payload = {"ok": True}
    if data is not None:
        payload.update(data)
    if message:
        payload["message"] = message
    return _json(payload)


def _require_auth(request):
    if not request.user.is_authenticated:
        return _err("No autenticado.", code="no_autenticado", status=401)
    return None


def _parse_body(request):
    try:
        body = json.loads(request.body or "{}")
    except (json.JSONDecodeError, ValueError):
        return None
    return body if isinstance(body, dict) else None


class MobileNoticesView(View):
    def get(self, request):
        error = _require_auth(request)
        if error:
            return error
        notices = notices_for(request).order_by("-created_at", "-pk")[:50]
        return _ok({"results": list(notices.values("title", "text", "created_at"))})


@method_decorator(csrf_exempt, name="dispatch")
class CompromisoListView(View):
    agenda = False
    """GET /api/v1/compromisos/"""

    def get(self, request):
        err = _require_auth(request)
        if err:
            return err

        if not get_access(request).can("achievements", "view"):
            return _err("No tienes permiso para consultar compromisos.", code="sin_permiso", status=403)

        qs = mobile_tube_scope(request, agenda=self.agenda)
        try:
            selected = selected_tube_delegation(request, tube_delegations(request.user))
        except PermissionDenied:
            return _err("Delegación fuera de alcance.", code="sin_permiso", status=403)
        if selected:
            qs = qs.filter(delegation_id=selected)
        if self.agenda and "periodo" in request.GET:
            period = requested_period(request.GET["periodo"])
            if period is None:
                return _err("El período seleccionado no está disponible.")
            request._sgr_period = period
        period = active_period(request)
        if period:
            qs = qs.filter(tubos_visibles_en(period))
        qs = qs.select_related(
            "delegation", "responsible__user", "organization", "source_task__goal__period",
            "source_task__assigned_to__user", "intake_period",
        ).annotate(
            atraso=Case(
                When(status__in=TUBO_ABIERTO, due_date__lt=timezone.localdate(), then=Value(0)),
                When(priority=True, then=Value(1)), default=Value(2), output_field=IntegerField(),
            ),
        ).order_by("atraso", "due_date", "-request_date", "-pk")

        unlinked = Task.alive.none()
        if self.agenda and get_access(request).can("tasks", "view"):
            unlinked = operational_records(request)["tasks"].filter(tube_entry__isnull=True)
            if selected:
                unlinked = unlinked.filter(goal__delegation_id=selected)

        agenda_data = {}
        if self.agenda:
            counts = dict(qs.order_by().values("status").annotate(total=Count("pk")).values_list("status", "total"))
            for status, total in unlinked.order_by().values("status").annotate(total=Count("pk")).values_list("status", "total"):
                key = AGENDA_STATUSES[status]
                counts[key] = counts.get(key, 0) + total
            agenda_data = {
                "resumen": {
                    "pendientes": counts.get("received", 0) + counts.get("pending", 0),
                    "en_proceso": counts.get("in_progress", 0),
                    "realizados": counts.get("done", 0),
                },
                "periodo": period.pk if period else None,
                "periodos": list(available_periods().values("id", "name")),
            }
            activities = Activity.alive.exclude(
                Exists(Evidence.alive.filter(
                    activity_id=OuterRef("pk"), review_status__in=(ReviewStatus.PENDING, ReviewStatus.APPROVED),
                ))
            )
            creatable = tareas_del_alcance(request) if get_access(request).can("tasks", "create") else Task.alive.none()
            qs = qs.annotate(
                actividad_elegible=Exists(activities.filter(task_id=OuterRef("source_task_id"))),
                tiene_actividades=Exists(Activity.alive.filter(task_id=OuterRef("source_task_id"))),
                admite_alta=Exists(creatable.filter(pk=OuterRef("source_task_id"))),
            )
            unlinked = unlinked.select_related("goal__period", "goal__delegation", "assigned_to__user").annotate(
                actividad_elegible=Exists(activities.filter(task_id=OuterRef("pk"))),
                tiene_actividades=Exists(Activity.alive.filter(task_id=OuterRef("pk"))),
            )

        estado = request.GET.get("estado", "")
        if self.agenda and estado == "por_gestionar":
            qs = qs.filter(status__in=(TubeEntry.Status.RECEIVED, TubeEntry.Status.PENDING))
            unlinked = unlinked.filter(status="Pendiente")
        elif estado in dict(TubeEntry.Status.choices):
            qs = qs.filter(status=estado)
            unlinked = unlinked.filter(status__in=[label for label, value in AGENDA_STATUSES.items() if value == estado])

        vencidos = request.GET.get("vencidos", "")
        if vencidos == "1":
            hoy = timezone.localdate()
            unlinked = unlinked.filter(due_date__lt=hoy).exclude(status="Completada")
            qs = qs.filter(
                status__in=(
                    TubeEntry.Status.RECEIVED,
                    TubeEntry.Status.PENDING,
                    TubeEntry.Status.IN_PROGRESS,
                ),
                due_date__lt=hoy,
            )

        busca = request.GET.get("busca", "").strip()
        if busca:
            code = busca.upper().removeprefix("TUB-")
            text = Q(title__icontains=busca)
            if code.isascii() and code.isdigit() and len(code) < 19:
                text |= Q(pk=int(code))
            if self.agenda:
                letters = Q(channel=TubeEntry.Channel.LETTERS)
                text = (~letters & text) | (letters & Q(source_task__title__icontains=busca))
            task_code = busca.upper().removeprefix("TAR-")
            task_search = Q(title__icontains=busca)
            if task_code.isascii() and task_code.isdecimal() and len(task_code) < 19:
                task_search |= Q(pk=int(task_code))
                if self.agenda and busca.upper().startswith("TAR-"):
                    text |= Q(source_task_id=int(task_code))
            qs = qs.filter(text)
            unlinked = unlinked.filter(task_search)

        try:
            limit = int(request.GET.get("limit", "20"))
        except ValueError:
            limit = 20
        try:
            offset = int(request.GET.get("offset", "0"))
        except ValueError:
            offset = 0
        limit = min(max(limit, 1), 100)

        total = qs.count()
        info = get_access(request)
        can_edit = info.can("achievements", "edit")
        if self.agenda:
            def entry_data(entry):
                task = entry.source_task
                can_submit = bool(task) and can_submit_task_evidence(request, task)
                data = serialize_entry(entry, can_edit=can_edit, can_submit=can_submit)
                data["tiene_actividades"] = entry.tiene_actividades
                return _evidence_actions(data, entry.admite_alta, entry.actividad_elegible)

            def task_data(task):
                data = serialize_agenda_task(task, can_submit=can_submit_task_evidence(request, task))
                data["tiene_actividades"] = task.tiene_actividades
                return _evidence_actions(data, info.can("tasks", "create"), task.actividad_elegible)

        if self.agenda and unlinked.exists():
            total += unlinked.count()
            results = _agenda_page(qs, unlinked, offset, limit, entry_data, task_data)
        elif self.agenda:
            results = [entry_data(entry) for entry in qs[offset:offset + limit]]
        else:
            results = [serialize_entry(e, can_edit=can_edit) for e in qs[offset:offset + limit]]

        return _ok({
            "results": results,
            "total": total,
            "offset": offset,
            "limit": limit,
            "has_more": offset + limit < total,
            **agenda_data,
        })


@method_decorator(csrf_exempt, name="dispatch")
class CompromisoDetailView(View):
    agenda = False
    """GET /api/v1/compromisos/<entry_id>/"""

    def get(self, request, entry_id=None, task_id=None):
        err = _require_auth(request)
        if err:
            return err

        if task_id is not None:
            task = _get_mobile_task(request, task_id)
            if isinstance(task, JsonResponse):
                return task
            data = serialize_agenda_task(task, detail=True, can_submit=can_submit_task_evidence(request, task))
            return _ok(_activity_options(request, task, data))

        entrada = _get_reviewable_entry(request, entry_id, agenda=self.agenda)
        if isinstance(entrada, JsonResponse):
            return entrada

        data = serialize_entry(
            entrada,
            include_activities=bool(entrada.source_task_id and can_read_task_evidence(request, entrada)),
            can_edit=get_access(request).can("achievements", "edit"),
            can_submit=can_submit_task_evidence(request, entrada.source_task),
            include_history=True,
            include_comments=True,
        )
        if self.agenda:
            _activity_options(request, entrada.source_task, data)
        return _ok(data)


def _activity_options(request, task, data):
    can_create = (
        task is not None and data["puede_subir_evidencia"] and get_access(request).can("tasks", "create")
        and tareas_del_alcance(request).filter(pk=task.pk).exists()
    )
    if can_create:
        data["alta_actividad"] = {
            "task": task.pk,
            "fecha": timezone.localdate().isoformat(),
            "items": list(items_de_la_tarea(task).values("id", "name", "code")),
        }
    eligible = any(activity["admite_evidencia"] for activity in data.get("actividades", ()))
    return _evidence_actions(data, can_create, eligible)


def _evidence_actions(data, can_create, has_eligible_activity):
    can_submit = data["puede_subir_evidencia"]
    data["puede_registrar_actividad"] = can_submit and can_create
    data["puede_adjuntar_foto"] = can_submit and (can_create or has_eligible_activity)
    if not data["puede_adjuntar_foto"]:
        if data["status"] not in TUBO_ABIERTO or data.get("tarea_completada"):
            reason = "El compromiso no está abierto para recibir fotografías."
        elif not data["es_tarea"]:
            reason = "Esta gestión necesita una tarea de Agenda asociada para recibir evidencias."
        elif not can_submit:
            reason = "Tu perfil no tiene permiso para adjuntar fotografías a esta tarea."
        else:
            reason = "No hay actividades disponibles para adjuntar fotos y tu perfil no puede registrar nuevas."
        data["motivo_no_adjuntar_foto"] = reason
    return data


@method_decorator(csrf_exempt, name="dispatch")
class MobileActivityView(View):
    """Alta móvil para la tarea autorizada, con las validaciones de Agenda."""

    @transaction.atomic
    def post(self, request, task_id):
        error = _require_auth(request)
        if error:
            return error
        if not get_access(request).can("tasks", "create"):
            return _err("Sin permiso para crear actividades.", status=403)
        task = tareas_del_alcance(request).select_for_update().filter(pk=task_id).first()
        if not task or not can_submit_task_evidence(request, task):
            return _err("Tarea no disponible.", status=404)
        if task.status == "Completada" or TubeEntry.objects.filter(source_task=task).exclude(status__in=TUBO_ABIERTO).exists():
            return _err("La tarea ya está cerrada.", status=409)
        body = _parse_body(request)
        if not body or any(not isinstance(v, str) for v in body.values()):
            return _err("Datos de actividad inválidos.")
        form = ActivityForm(body)
        form.fields["item"].queryset = items_de_la_tarea(task)
        if not form.is_valid():
            return _err(" ".join(e for errors in form.errors.values() for e in errors),
                        errors=form.errors.get_json_data())
        activity = form.save(commit=False)
        activity.task = task
        activity.save()
        vincular_tubo(task, request.user, buscar_migracion_anterior=True)
        return _ok({"actividad_id": activity.pk, "codigo": activity.code})


@method_decorator(csrf_exempt, name="dispatch")
class CompromisoCloseView(View):
    """POST /api/v1/compromisos/<entry_id>/cerrar/"""

    @transaction.atomic
    def post(self, request, entry_id):
        err = _require_auth(request)
        if err:
            return err

        entrada = _get_reviewable_entry(request, entry_id, lock=True)
        if isinstance(entrada, JsonResponse):
            return entrada

        if entrada.status == TubeEntry.Status.DONE:
            return _err("El compromiso ya está cerrado.", code="ya_cerrado", status=400)

        if entrada.source_task_id:
            info = get_access(request)
            if not info.can("achievements", "edit"):
                return _err("No tienes permiso para cerrar compromisos de tarea.", code="sin_permiso", status=403)
            return _err("Este compromiso pertenece a una tarea y no se cierra desde el móvil.", code="no_cerrable_desde_movil", status=400)

        info = get_access(request)
        if not info.can("achievements", "edit"):
            return _err("No tienes permiso para cerrar compromisos.", code="sin_permiso", status=403)

        if request.content_type and request.content_type.startswith("multipart/form-data"):
            codigo = request.POST.get("codigo", "").strip().upper()
            foto = request.FILES.get("foto")
        else:
            body = _parse_body(request)
            if body is None:
                return _err("Cuerpo JSON inválido.", code="json_invalido", status=400)
            codigo = (body.get("codigo") or "").strip().upper()
            foto = None

        errors = {}
        if not codigo:
            errors["codigo"] = "Ingresa el código de verificación."
        elif codigo != entrada.verification_code:
            errors["codigo"] = "El código no coincide con el de la solicitud."

        if not foto:
            errors["foto"] = "Debe adjuntar la foto de respaldo."
        else:
            try:
                validate_image_file(foto)
            except ValidationError as exc:
                errors["foto"] = " ".join(exc.messages)

        if errors:
            return _err("Corrige los errores indicados.", code="errores_validacion", errors=errors, status=400)

        with transaction.atomic():
            entrada.proof_image = foto
            entrada.status = TubeEntry.Status.DONE
            entrada.completed_at = timezone.now()
            entrada.priority = False
            entrada.save(update_fields=["proof_image", "status", "completed_at", "priority", "updated_at"])

        from portal.tubes_views import registrar_cambio
        registrar_cambio(
            entrada, "closed", request.user,
            de=entrada.get_status_display(), a="Realizado",
            notas="Cerrado desde la app móvil con foto y código.",
        )

        return _ok(message=f"{entrada.code} cerrado como realizado.", data={
            "id": entrada.pk,
            "status": entrada.status,
            "status_label": "Realizado",
            "completed_at": entrada.completed_at.isoformat() if entrada.completed_at else None,
        })


@method_decorator(csrf_exempt, name="dispatch")
class CompromisoEvidenceView(View):
    agenda = False
    """POST /api/v1/compromisos/<entry_id>/evidencia/"""

    @transaction.atomic
    def post(self, request, entry_id=None, task_id=None):
        err = _require_auth(request)
        if err:
            return err

        if task_id is not None:
            task = _get_mobile_task(request, task_id)
            if isinstance(task, JsonResponse):
                return task
            task = tareas_del_alcance(request).select_for_update().filter(pk=task.pk).first()
        else:
            entrada = _get_reviewable_entry(request, entry_id, lock=True, agenda=self.agenda)
            if isinstance(entrada, JsonResponse):
                return entrada
            task = entrada.source_task

        if task is None:
            return _err("Este compromiso necesita una tarea de Agenda asociada.", code="sin_actividades", status=400)
        if not can_submit_task_evidence(request, task):
            return _err("No tienes autorización para subir evidencia a esta tarea.", code="sin_permiso", status=403)

        is_multipart = request.content_type == "multipart/form-data"
        new_activity = None
        key = ""
        if is_multipart:
            activity_id = request.POST.get("actividad_id")
            foto = request.FILES.get("foto")
            new_activity = request.POST.get("actividad_nueva")
            key = request.POST.get("envio_id", "")
        else:
            body = _parse_body(request)
            if body is None:
                return _err("Cuerpo JSON inválido.", code="json_invalido", status=400)
            activity_id = body.get("actividad_id")
            foto = None

        if key and not re.fullmatch(r"[a-f0-9]{32}", key):
            return _err("Identificador de envío inválido.")
        if new_activity is not None:
            if not (self.agenda and get_access(request).can("tasks", "create")
                    and tareas_del_alcance(request).filter(pk=task.pk).exists()):
                return _err("No tienes permiso para registrar una actividad en esta tarea.", code="sin_permiso", status=403)
            if activity_id or not key:
                return _err("Elige una actividad existente o registra una nueva con un identificador de envío.")

        employee = getattr(request.user, "employee", None)
        if key:
            # El nombre persistido conserva la clave entre reintentos sin agregar
            # un modelo ni depender de que la respuesta llegue al teléfono.
            previous = Evidence.alive.select_for_update().filter(
                activity__task=task, submitted_by=employee, file__contains=f"_movil-{key}",
            ).select_related("activity").first()
            if previous:
                if activity_id and str(previous.activity_id) != str(activity_id):
                    return _err("Este envío ya se usó para otra actividad.", status=409)
                return self.receipt(previous, "La fotografía ya fue recibida.")

        if task.status == "Completada" or TubeEntry.alive.filter(source_task=task).exclude(status__in=TUBO_ABIERTO).exists():
            return _err("La tarea ya está cerrada y no admite evidencias.", code="tarea_cerrada", status=409)

        activity = None
        form = None
        if new_activity is not None:
            try:
                fields = json.loads(new_activity)
            except ValueError:
                fields = None
            if not isinstance(fields, dict) or any(not isinstance(value, str) for value in fields.values()):
                return _err("Datos de actividad inválidos.")
            form = ActivityForm(fields)
            form.fields["item"].queryset = items_de_la_tarea(task)
            if not form.is_valid():
                return _err(" ".join(error for errors in form.errors.values() for error in errors),
                            code="actividad_invalida", errors=form.errors.get_json_data())
        else:
            activities = list(task_activities(task.pk))
            if not activities:
                return _err("Registra una actividad para adjuntar la fotografía.", code="sin_actividades", status=400)
            if activity_id:
                try:
                    activity_id = int(activity_id)
                except (TypeError, ValueError):
                    return _err("ID de actividad inválido.", code="actividad_invalida", status=400)
                activity = next((a for a in activities if a.pk == activity_id), None)
                if activity is None:
                    return _err("La actividad no pertenece a este compromiso.", code="actividad_no_pertenece", status=400)
            elif len(activities) == 1:
                activity = activities[0]
            else:
                return _err("Selecciona la actividad que respalda la fotografía.", code="actividad_requerida", status=400)

        errors = {}
        if not foto:
            errors["foto"] = "Debe adjuntar una imagen."
        else:
            try:
                validate_image_file(foto)
            except ValidationError as exc:
                errors["foto"] = " ".join(exc.messages)

        if errors:
            return _err("Corrige los errores indicados.", code="errores_validacion", errors=errors, status=400)
        if key:
            foto.name = f"movil-{key}{PurePath(foto.name).suffix.lower()}"

        try:
            with transaction.atomic():
                if form is not None:
                    activity = form.save(commit=False)
                    activity.task = task
                    activity.save()
                evidence, _ = guardar_evidencia_actividad(activity.pk, foto, employee, request.user)
        except EvidenceSubmissionConflict as exc:
            return _err(
                " ".join(exc.messages),
                code=exc.code,
                status=409,
            )
        except ValidationError as exc:
            return _err(
                "Corrige los errores indicados.",
                code="errores_validacion",
                errors={"foto": " ".join(exc.messages)},
                status=400,
            )

        return self.receipt(evidence, "Fotografía enviada a revisión.")

    @staticmethod
    def receipt(evidence, message):
        return _ok(message=message, data={
            "evidencia_id": evidence.pk,
            "actividad_id": evidence.activity_id,
            "actividad_nombre": evidence.activity.name,
        })


class TubeProofImageView(View):
    """Descarga autenticada de la foto de respaldo de un compromiso."""

    def get(self, request, entry_id):
        err = _require_auth(request)
        if err:
            return err

        entrada = _get_reviewable_entry(request, entry_id)
        if isinstance(entrada, JsonResponse):
            return entrada
        if not entrada.proof_image:
            return _err("Archivo no encontrado.", code="no_encontrado", status=404)

        response = protected_file_response(entrada.proof_image.name)
        if response is None:
            return _err("Archivo no encontrado.", code="no_encontrado", status=404)
        return response


class EvidenceFileView(View):
    agenda = False
    """Descarga autenticada de una evidencia asociada al compromiso."""

    def get(self, request, evidence_id, entry_id=None, task_id=None):
        err = _require_auth(request)
        if err:
            return err

        if task_id is not None:
            task = _get_mobile_task(request, task_id)
            if isinstance(task, JsonResponse):
                return task
        else:
            entrada = _get_reviewable_entry(request, entry_id, agenda=self.agenda)
            if isinstance(entrada, JsonResponse):
                return entrada
            if not entrada.source_task_id or not can_read_task_evidence(request, entrada):
                return _err("Archivo no encontrado.", code="no_encontrado", status=404)
            task = entrada.source_task

        evidencia = Evidence.alive.filter(
            pk=evidence_id,
            activity__task_id=task.pk,
            activity__deleted_at__isnull=True,
        ).first()
        if evidencia is None:
            return _err("Archivo no encontrado.", code="no_encontrado", status=404)

        name = evidence_storage_name(evidencia)
        response = protected_file_response(name)
        if response is None:
            return _err("Archivo no encontrado.", code="no_encontrado", status=404)
        return response


def _agenda_page(entries, tasks, offset, limit, entry_data, task_data):
    tasks = tasks.select_related("goal__period", "goal__delegation", "assigned_to__user")
    order_fields = ("atraso", "due_date", "record_type", "pk")
    entries_keys = entries.order_by().annotate(record_type=Value(0)).values(*order_fields)
    tasks_keys = tasks.order_by().annotate(
        atraso=Case(
            When(due_date__lt=timezone.localdate(), status__in=("Pendiente", "En Progreso"), then=Value(0)),
            default=Value(2), output_field=IntegerField(),
        ),
        record_type=Value(1),
    ).values(*order_fields)
    keys = list(entries_keys.union(tasks_keys).order_by("atraso", "due_date", "record_type", "pk")[offset:offset + limit])
    matched_entries = entries.in_bulk(row["pk"] for row in keys if row["record_type"] == 0)
    matched_tasks = tasks.in_bulk(row["pk"] for row in keys if row["record_type"] == 1)
    return [
        task_data(matched_tasks[row["pk"]]) if row["record_type"]
        else entry_data(matched_entries[row["pk"]])
        for row in keys
    ]


def _get_mobile_task(request, task_id):
    info = get_access(request)
    if not info.can("tasks", "view"):
        return _err("No tienes permiso para consultar tareas.", code="sin_permiso", status=403)
    task = tareas_del_alcance(request).filter(
        Q(tube_entry__isnull=True) | Q(assigned_to__user=request.user),
        pk=task_id,
    ).select_related("goal__period", "goal__delegation", "assigned_to__user").first()
    if task is None:
        return _err("Tarea no encontrada.", code="no_encontrado", status=404)
    return task


def _get_reviewable_entry(request, entry_id, lock=False, agenda=False):
    """Devuelve la TubeEntry si el usuario puede verla, o JsonResponse de error."""
    from django.http import Http404

    if not get_access(request).can("achievements", "view"):
        return _err("No tienes permiso para consultar compromisos.", code="sin_permiso", status=403)

    try:
        queryset = mobile_tube_scope(request, agenda=agenda)
        queryset = queryset.select_related("source_task__goal", "source_task__assigned_to__user")
        entrada = locked_tube(queryset, entry_id) if lock else queryset.get(pk=entry_id)
    except (TubeEntry.DoesNotExist, Http404):
        return _err("Compromiso no encontrado o no tienes acceso.", code="no_encontrado", status=404)
    return entrada
