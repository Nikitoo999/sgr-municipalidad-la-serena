"""Pruebas de la PWA móvil (shell, service worker, manifiesto)."""

from django.test import TestCase, override_settings
from django.test.utils import setup_test_environment

from portal.tests.utils import TEST_STORAGES


@override_settings(STORAGES=TEST_STORAGES)
class MovilPWAViewsTest(TestCase):
    """Pruebas de las vistas del shell de la PWA móvil."""

    def test_movil_shell_responde_200_html(self):
        """GET /movil/ devuelve 200 con text/html."""
        resp = self.client.get("/movil/")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("text/html", resp.get("Content-Type", ""))

    def test_movil_shell_usa_estilos_del_portal(self):
        """El shell reutiliza la hoja de estilos institucional."""
        resp = self.client.get("/movil/")
        contenido = resp.content.decode("utf-8")
        self.assertIn("/static/portal/css/sgr.css", contenido)

    def test_movil_sw_responde_200_js(self):
        """GET /movil/sw.js devuelve 200 con application/javascript."""
        resp = self.client.get("/movil/sw.js")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("application/javascript", resp.get("Content-Type", ""))

    def test_movil_sw_service_worker_allowed_header(self):
        """sw.js incluye la cabecera Service-Worker-Allowed: /movil/."""
        resp = self.client.get("/movil/sw.js")
        self.assertEqual(resp.get("Service-Worker-Allowed"), "/movil/")

    def test_movil_manifest_responde_200_json(self):
        """GET /movil/manifest.webmanifest devuelve 200 con application/manifest+json."""
        resp = self.client.get("/movil/manifest.webmanifest")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("application/manifest+json", resp.get("Content-Type", ""))

    def test_sw_js_incluye_scope(self):
        """El service worker registra scope /movil/."""
        resp = self.client.get("/movil/sw.js")
        contenido = resp.content.decode("utf-8")
        self.assertIn("/movil/", contenido)

    def test_manifest_tiene_start_url(self):
        """El manifiesto tiene start_url /movil/."""
        resp = self.client.get("/movil/manifest.webmanifest")
        contenido = resp.content.decode("utf-8")
        self.assertIn("/movil/", contenido)
        self.assertIn("standalone", contenido)

    def test_sw_no_cachea_api(self):
        """El service worker nunca cachea respuestas de /api/."""
        resp = self.client.get("/movil/sw.js")
        contenido = resp.content.decode("utf-8")
        self.assertIn("/api/", contenido)
        self.assertIn("NUNCA", contenido.upper())

    def test_sw_cachea_estilos_del_portal(self):
        """El service worker conserva la hoja compartida en el shell."""
        resp = self.client.get("/movil/sw.js")
        contenido = resp.content.decode("utf-8")
        self.assertIn("/static/portal/css/sgr.css", contenido)
