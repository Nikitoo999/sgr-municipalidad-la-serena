"""Autenticación de la API móvil (JSON).

Endpoints:
- POST /api/v1/auth/login/   -> {ok, token, user, debe_cambiar_clave}
- POST /api/v1/auth/logout/  -> {ok}
- GET  /api/v1/auth/user/    -> {ok, user}
- POST /api/v1/auth/cambiar-clave/ -> {ok}
"""

import logging
import json

from django.contrib.auth import authenticate, logout as auth_logout, update_session_auth_hash, login as auth_login
from django.contrib.auth.hashers import check_password
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.http import JsonResponse
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_exempt
from django.views.generic import View

from portal.access import get_role

logger = logging.getLogger(__name__)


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


@method_decorator(csrf_exempt, name="dispatch")
class ApiLoginView(View):
    def post(self, request):
        try:
            body = json.loads(request.body or "{}")
        except (json.JSONDecodeError, ValueError):
            return _err("Cuerpo JSON inválido.", code="json_invalido", status=400)

        username = (body.get("username") or "").strip()
        password = body.get("password") or ""

        if not username or not password:
            return _err("Ingresa usuario o correo y contraseña.", code="campos_requeridos", status=400)

        user = authenticate(request, username=username, password=password)
        if user is None:
            return _err("El usuario o la contraseña no son correctos.", code="credenciales_invalidas", status=401)

        if not user.is_active:
            return _err("Tu cuenta está inactiva. Comunícate con el coordinador o delegado de tu delegación.", code="cuenta_inactiva", status=401)

        auth_login(request, user)

        employee = getattr(user, "employee", None)
        role = get_role(user)
        debe_cambiar = bool(employee and employee.must_change_password)

        request.session.save()
        token = request.session.session_key or ""

        return _ok({
            "token": token,
            "user": {
                "username": user.username,
                "email": user.email or "",
                "first_name": user.first_name or "",
                "last_name": user.last_name or "",
                "full_name": employee.full_name if employee else (user.get_full_name() or user.username),
                "rut": employee.rut if employee else "",
                "role": role.name if role else "",
                "scope": role.scope if role else "",
            },
            "debe_cambiar_clave": debe_cambiar,
        })


@method_decorator(csrf_exempt, name="dispatch")
class ApiLogoutView(View):
    def post(self, request):
        auth_logout(request)
        return _ok(message="Sesión cerrada.")


@method_decorator(csrf_exempt, name="dispatch")
class ApiUserView(View):
    def get(self, request):
        if not request.user.is_authenticated:
            return _err("No autenticado.", code="no_autenticado", status=401)

        employee = getattr(request.user, "employee", None)
        role = get_role(request.user)
        return _ok({
            "user": {
                "username": request.user.username,
                "email": request.user.email or "",
                "first_name": request.user.first_name or "",
                "last_name": request.user.last_name or "",
                "full_name": employee.full_name if employee else (request.user.get_full_name() or request.user.username),
                "rut": employee.rut if employee else "",
                "role": role.name if role else "",
                "scope": role.scope if role else "",
            },
            "debe_cambiar_clave": bool(employee and employee.must_change_password),
        })


@method_decorator(csrf_exempt, name="dispatch")
class ApiChangePasswordView(View):
    def post(self, request):
        if not request.user.is_authenticated:
            return _err("No autenticado.", code="no_autenticado", status=401)

        try:
            body = json.loads(request.body or "{}")
        except (json.JSONDecodeError, ValueError):
            return _err("Cuerpo JSON inválido.", code="json_invalido", status=400)

        current_password = body.get("clave_actual") or ""
        new_password = body.get("nueva_clave") or ""
        confirm_password = body.get("confirmar_clave") or ""

        errors = {}
        user = request.user

        if not current_password:
            errors["clave_actual"] = "Ingresa tu contraseña actual."
        elif not user.check_password(current_password):
            errors["clave_actual"] = "La contraseña actual no es correcta."

        if not new_password:
            errors["nueva_clave"] = "Ingresa una nueva contraseña."
        elif len(new_password) < 8:
            errors["nueva_clave"] = "La contraseña debe tener al menos 8 caracteres."
        elif not any(c.isupper() for c in new_password):
            errors["nueva_clave"] = "La contraseña debe tener al menos una mayúscula."
        elif not any(c.islower() for c in new_password):
            errors["nueva_clave"] = "La contraseña debe tener al menos una minúscula."
        elif not any(c.isdigit() for c in new_password):
            errors["nueva_clave"] = "La contraseña debe tener al menos un número."
        elif user.check_password(new_password):
            errors["nueva_clave"] = "La nueva contraseña no puede ser igual a la actual."

        if new_password != confirm_password:
            errors["confirmar_clave"] = "Las contraseñas no coinciden."

        if not errors:
            try:
                validate_password(new_password, user)
            except DjangoValidationError as exc:
                errors["nueva_clave"] = " ".join(exc.messages)

        if errors:
            return _err("Corrige los errores indicados.", code="errores_validacion", errors=errors, status=400)

        user.set_password(new_password)
        user.save()
        update_session_auth_hash(request, user)

        employee = getattr(user, "employee", None)
        if employee is not None:
            employee.must_change_password = False
            employee.save(update_fields=["must_change_password"])

        return _ok(message="Contraseña actualizada correctamente.")