"""Configuración local y aislada para la Evaluación Sumativa IV."""

import os

os.environ["PYTHON_DOTENV_DISABLED"] = "1"

from .settings import *  # noqa: E402,F403

EV4_RUNTIME = BASE_DIR / "data" / "ev4-testing"  # noqa: F405

DEBUG = True
SECRET_KEY = "ev4-testing-local-only"
ALLOWED_HOSTS = ["127.0.0.1", "localhost"]
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": EV4_RUNTIME / "sgr-selenium.sqlite3",
        "TEST": {"NAME": ":memory:"},
    },
}
CHANNEL_LAYERS = {
    "default": {"BACKEND": "channels.layers.InMemoryChannelLayer"},
}
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
MEDIA_ROOT = EV4_RUNTIME / "media"
STATIC_ROOT = EV4_RUNTIME / "staticfiles"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}
