"""Vistas de la API móvil (JSON) para compromisos, evidencias y cierre."""

import json
import logging

from django.core.files.base import ContentFile
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import JsonResponse
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_exempt
from django.views.generic import View
from django.utils import timezone

from portal.access import get_access
from portal.tubes_views import tubos_del_alcance, reviewable_tubes, locked_tube, task_activities
from portal.api.serializers import serialize_entry
from operaciones.models import TubeEntry, Evidence, Activity, RecordComment
from portal.validators import validate_image_file

logger = logging.getLogger(__name__)

MAX_IMAGE_BYTES = 2 * 1024 * 1024  # 2 MB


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
        return json.loads(request.body or "{}")
    except (json.JSONDecodeError, ValueError):
        return None


@method_decorator(csrf_exempt, name="dispatch")
class CompromisoListView(View):
    """GET /api/v1/compromisos/"""

    def get(self, request):
        err = _require_auth(request)
        if err:
            return err

        qs = tubos_del_alcance(request).select_related(
            "delegation", "responsible__user", "organization",
        ).order_by("-request_date", "-pk")

        estado = request.GET.get("estado", "")
        if estado in dict(TubeEntry.Status.choices):
            qs = qs.filter(status=estado)

        vencidos = request.GET.get("vencidos", "")
        if vencidos == "1":
            hoy = timezone.localdate()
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
            from django.db.models import Q
            qs = qs.filter(Q(code__icontains=busca) | Q(title__icontains=busca))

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
        page = qs[offset:offset + limit]
        results = [serialize_entry(e) for e in page]

        return _ok({
            "results": results,
            "total": total,
            "offset": offset,
            "limit": limit,
            "has_more": offset + limit < total,
        })


@method_decorator(csrf_exempt, name="dispatch")
class CompromisoDetailView(View):
    """GET /api/v1/compromisos/<entry_id>/"""

    def get(self, request, entry_id):
        err = _require_auth(request)
        if err:
            return err

        entrada = _get_reviewable_entry(request, entry_id)
        if isinstance(entrada, JsonResponse):
            return entrada

        data = serialize_entry(
            entrada,
            include_activities=True,
            include_history=True,
            include_comments=True,
        )
        return _ok(data)


@method_decorator(csrf_exempt, name="dispatch")
class CompromisoCloseView(View):
    """POST /api/v1/compromisos/<entry_id>/cerrar/"""

    def post(self, request, entry_id):
        err = _require_auth(request)
        if err:
            return err

        entrada = _get_reviewable_entry(request, entry_id)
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

        from django.db import transaction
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
    """POST /api/v1/compromisos/<entry_id>/evidencia/"""

    def post(self, request, entry_id):
        err = _require_auth(request)
        if err:
            return err

        entrada = _get_reviewable_entry(request, entry_id)
        if isinstance(entrada, JsonResponse):
            return entrada

        if not entrada.source_task_id:
            return _err("Este compromiso no tiene actividades asociadas.", code="sin_actividades", status=400)

        actividades = list(task_activities(entrada.source_task_id))
        if not actividades:
            return _err("No hay actividades para este compromiso.", code="sin_actividades", status=400)

        actividad_id = None
        if request.content_type and request.content_type.startswith("multipart/form-data"):
            actividad_id = request.POST.get("actividad_id")
            foto = request.FILES.get("foto")
        else:
            body = _parse_body(request)
            if body is None:
                return _err("Cuerpo JSON inválido.", code="json_invalido", status=400)
            actividad_id = body.get("actividad_id")
            foto = None

        if actividad_id:
            try:
                actividad_id = int(actividad_id)
            except (TypeError, ValueError):
                return _err("ID de actividad inválido.", code="actividad_invalida", status=400)
            actividad = next((a for a in actividades if a.pk == actividad_id), None)
            if actividad is None:
                return _err("La actividad no pertenece a este compromiso.", code="actividad_no_pertenece", status=400)
        elif len(actividades) == 1:
            actividad = actividades[0]
            actividad_id = actividad.pk
        else:
            return _err("Debes especificar la actividad (actividad_id).", code="actividad_requerida", status=400)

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

        from django.db import transaction
        with transaction.atomic():
            evidencia = Evidence.objects.create(
                activity=actividad,
                file=foto,
                submitted_by=request.user.employee if hasattr(request.user, "employee") else None,
            )

        return _ok(message="Evidencia subida correctamente.", data={
            "evidencia_id": evidencia.pk,
            "actividad_id": actividad.pk,
            "actividad_nombre": actividad.name,
        })


def _get_reviewable_entry(request, entry_id):
    """Devuelve la TubeEntry si el usuario puede verla, o JsonResponse de error."""
    from django.shortcuts import get_object_or_404
    try:
        entrada = locked_tube(reviewable_tubes(request), entry_id)
        return entrada
    except TubeEntry.DoesNotExist:
        return _err("Compromiso no encontrado o no tienes acceso.", code="no_encontrado", status=404)
    except PermissionDenied:
        return _err("No tienes acceso a este compromiso.", code="sin_acceso", status=403)