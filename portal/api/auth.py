"""Autenticación de la API móvil (JSON).

Endpoints:
- POST /api/v1/auth/login/   -> {ok, token, user, debe_cambiar_clave}
- POST /api/v1/auth/logout/  -> {ok}
- GET  /api/v1/auth/user/    -> {ok, user}
- POST /api/v1/auth/cambiar-clave/ -> {ok}
"""

import json

from django.contrib.auth import (
    authenticate,
    login as auth_login,
    logout as auth_logout,
    update_session_auth_hash,
)
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.http import JsonResponse
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_exempt
from django.views.generic import View

from portal.access import get_role
from portal.login_lockout import (
    clear_login_failures,
    is_login_locked_out,
    record_failed_login,
)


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
        if not isinstance(body, dict):
            return _err("Cuerpo JSON inválido.", code="json_invalido", status=400)

        username_value = body.get("username")
        password = body.get("password")
        if not isinstance(username_value, str) or not isinstance(password, str):
            return _err("Ingresa usuario o correo y contraseña.", code="campos_requeridos", status=400)
        username = username_value.strip()
        password = password or ""

        if not username or not password:
            return _err("Ingresa usuario o correo y contraseña.", code="campos_requeridos", status=400)

        if is_login_locked_out(request, username):
            return _err(
                "Has superado el límite de intentos. Espera 10 minutos antes de volver a intentar.",
                code="intentos_bloqueados",
                status=429,
            )

        user = authenticate(request, username=username, password=password)
        if user is None or not user.is_active or get_role(user) is None:
            locked = record_failed_login(request, username)
            return _err(
                "Has superado el límite de intentos. Espera 10 minutos antes de volver a intentar."
                if locked else "El usuario o la contraseña no son correctos.",
                code="intentos_bloqueados" if locked else "credenciales_invalidas",
                status=429 if locked else 401,
            )

        clear_login_failures(request, username)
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
                "delegation": employee.delegation.name if employee and employee.delegation_id else "",
            },
            "debe_cambiar_clave": debe_cambiar,
        })


@method_decorator(csrf_exempt, name="dispatch")
class ApiLogoutView(View):
    def post(self, request):
        if not request.user.is_authenticated:
            return _err("No autenticado.", code="no_autenticado", status=401)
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
                "delegation": employee.delegation.name if employee and employee.delegation_id else "",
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
        if not isinstance(body, dict):
            return _err("Cuerpo JSON inválido.", code="json_invalido", status=400)

        current_password = body.get("clave_actual")
        new_password = body.get("nueva_clave")
        confirm_password = body.get("confirmar_clave")
        current_password = current_password if isinstance(current_password, str) else ""
        new_password = new_password if isinstance(new_password, str) else ""
        confirm_password = confirm_password if isinstance(confirm_password, str) else ""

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

        request.session.save()
        return _ok(
            data={"token": request.session.session_key},
            message="Contraseña actualizada correctamente.",
        )
