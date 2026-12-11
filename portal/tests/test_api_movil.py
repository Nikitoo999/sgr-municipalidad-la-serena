"""Pruebas del contrato de la API móvil."""

from datetime import date

from django.test import TestCase, override_settings

from operaciones.models import Activity, Evidence, Task, TubeEntry
from portal.tests.helpers import (
    DEMO_PASSWORD,
    ensure_roles,
    make_delegation,
    make_employee,
)
from portal.tests.utils import TEST_STORAGES
from sgr_core.models import InstitutionalGoal, Period


@override_settings(STORAGES=TEST_STORAGES)
class ApiMovilAuthenticationTests(TestCase):
    def setUp(self):
        roles = ensure_roles()
        delegation = make_delegation("Centro", "CEN")
        self.employee = make_employee(
            "api_movil",
            "11.111.111-1",
            delegation,
            roles["ROL04"],
            email="api_movil@example.test",
        )

    def login(self):
        response = self.client.post(
            "/api/v1/auth/login/",
            {"username": "api_movil", "password": DEMO_PASSWORD},
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        return response.json()["token"]

    def test_bearer_autentica_sin_cookie(self):
        token = self.login()
        self.client.cookies.clear()

        response = self.client.get(
            "/api/v1/auth/user/",
            HTTP_AUTHORIZATION=f"Bearer {token}",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["user"]["username"], "api_movil")

    def test_bearer_invalido_retorna_no_autenticado(self):
        response = self.client.get(
            "/api/v1/auth/user/",
            HTTP_AUTHORIZATION="Bearer token-invalido",
        )

        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()["code"], "no_autenticado")


@override_settings(STORAGES=TEST_STORAGES)
class ApiMovilEvidenceTests(TestCase):
    def setUp(self):
        roles = ensure_roles()
        delegation = make_delegation("Norte", "NOR")
        employee = make_employee(
            "api_evidencia",
            "22.222.222-2",
            delegation,
            roles["ROL04"],
            email="api_evidencia@example.test",
        )
        period = Period.objects.create(
            name="T1 2026",
            start_date=date(2026, 1, 1),
            end_date=date(2026, 3, 31),
            quarter=1,
        )
        goal = InstitutionalGoal.objects.create(
            name="Visitas",
            period=period,
            delegation=delegation,
        )
        task = Task.objects.create(
            goal=goal,
            title="Recorridos",
            due_date=date(2026, 3, 31),
            assigned_to=employee,
        )
        self.entry = TubeEntry.objects.create(
            delegation=delegation,
            title="Visita territorial",
            requester="Vecina",
            request_date=date(2026, 2, 1),
            responsible=employee,
            source_task=task,
        )
        activity = Activity.objects.create(
            task=task,
            name="Visita al sector",
            execution_date=date(2026, 2, 2),
        )
        self.evidence = Evidence.objects.create(
            activity=activity,
            submitted_by=employee,
            image_url="/media/evidencias/visita.png",
            review_status="approved",
            is_validated=True,
        )

        response = self.client.post(
            "/api/v1/auth/login/",
            {"username": "api_evidencia", "password": DEMO_PASSWORD},
            content_type="application/json",
        )
        self.token = response.json()["token"]

    def test_detalle_incluye_evidencias_de_actividades(self):
        response = self.client.get(
            f"/api/v1/compromisos/{self.entry.pk}/",
            HTTP_AUTHORIZATION=f"Bearer {self.token}",
        )

        self.assertEqual(response.status_code, 200)
        evidence = response.json()["actividades"][0]["evidencias"][0]
        self.assertEqual(evidence["id"], self.evidence.pk)
        self.assertEqual(evidence["file_url"], "/media/evidencias/visita.png")
        self.assertTrue(evidence["is_validated"])
        self.assertEqual(evidence["review_status"], "approved")
