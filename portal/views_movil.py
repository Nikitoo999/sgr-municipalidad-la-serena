"""Vistas para la PWA móvil del SGR.

Entrega el shell de la aplicación (HTML + CSS + JS) en /movil/,
el service worker en /movil/sw.js y el manifiesto en /movil/manifest.webmanifest.
"""

from django.http import HttpResponse
from django.shortcuts import render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET
from django.conf import settings
import os


@never_cache
def movil_shell(request):
    """Shell de la PWA: entrega el HTML que carga la app de una sola página."""
    return render(request, "movil/shell.html")


@never_cache
@require_GET
def movil_sw(request):
    """Service worker con scope /movil/.

    Responde con Content-Type: application/javascript y la cabecera
    Service-Worker-Allowed: /movil/ para que el navegador lo registre
    con ese alcance.
    """
    sw_path = os.path.join(
        settings.BASE_DIR, "portal", "static", "movil", "sw.js",
    )
    with open(sw_path, "r", encoding="utf-8") as f:
        content = f.read()
    response = HttpResponse(content, content_type="application/javascript")
    response["Service-Worker-Allowed"] = "/movil/"
    return response


@never_cache
@require_GET
def movil_manifest(request):
    """Manifiesto de la PWA."""
    manifest_path = os.path.join(
        settings.BASE_DIR, "portal", "static", "movil", "manifest.webmanifest",
    )
    with open(manifest_path, "r", encoding="utf-8") as f:
        content = f.read()
    response = HttpResponse(content, content_type="application/manifest+json")
    return response
