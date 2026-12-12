"""Bloqueo compartido de intentos fallidos para login web y API móvil."""

import hashlib

from django.contrib.auth import get_user_model
from django.core.cache import caches

LOGIN_MAX_ATTEMPTS = 5
LOGIN_LOCKOUT_WINDOW = 10 * 60
cache = caches["login_lockout"]


def _cache_key(request, username):
    value = (username or "").strip()
    user_model = get_user_model()
    if "@" in value:
        user = user_model.objects.filter(email__iexact=value).only("pk").first()
    else:
        user = user_model.objects.filter(username__iexact=value).only("pk").first()

    identity = f"user:{user.pk}" if user else f"input:{value.casefold()}"
    remote_addr = request.META.get("REMOTE_ADDR", "unknown")
    digest = hashlib.sha256(f"{remote_addr}\0{identity}".encode("utf-8")).hexdigest()
    return f"login_attempts:{digest}"


def is_login_locked_out(request, username):
    return cache.get(_cache_key(request, username), 0) >= LOGIN_MAX_ATTEMPTS


def record_failed_login(request, username):
    key = _cache_key(request, username)
    if cache.add(key, 1, LOGIN_LOCKOUT_WINDOW):
        attempts = 1
    else:
        try:
            attempts = cache.incr(key)
        except ValueError:
            cache.set(key, 1, LOGIN_LOCKOUT_WINDOW)
            attempts = 1
        else:
            if not cache.touch(key, LOGIN_LOCKOUT_WINDOW):
                cache.set(key, 1, LOGIN_LOCKOUT_WINDOW)
                attempts = 1
    return attempts >= LOGIN_MAX_ATTEMPTS


def clear_login_failures(request, username):
    cache.delete(_cache_key(request, username))
