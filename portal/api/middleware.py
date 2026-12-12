"""Autenticación Bearer para la API móvil."""

from django.contrib.auth import get_user
from django.contrib.sessions.backends.db import SessionStore


class BearerSessionAuthenticationMiddleware:
    """Reconoce el token de sesión enviado por la PWA en `/api/v1/`."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.path.startswith("/api/v1/"):
            scheme, _, token = request.headers.get("Authorization", "").partition(" ")
            if scheme.lower() == "bearer" and token:
                request.session = SessionStore(session_key=token)
                request.user = get_user(request)

        return self.get_response(request)
