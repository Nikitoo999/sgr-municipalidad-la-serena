"""Autenticación Bearer para la API móvil."""

from django.conf import settings
from django.contrib.auth import get_user
from django.contrib.auth.models import AnonymousUser
from django.utils.module_loading import import_string

SessionStore = import_string(f"{settings.SESSION_ENGINE}.SessionStore")


class BearerSessionAuthenticationMiddleware:
    """Reconoce el token de sesión enviado por la PWA en `/api/v1/`."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.path.startswith("/api/v1/"):
            scheme, _, token = request.headers.get("Authorization", "").partition(" ")
            request.user = AnonymousUser()
            if (
                scheme.lower() == "bearer"
                and token
                and token == token.strip()
                and not any(char.isspace() for char in token)
                and len(token) <= 128
            ):
                request.session = SessionStore(session_key=token)
                user = get_user(request)
                if user.is_authenticated:
                    request.user = user

        return self.get_response(request)
