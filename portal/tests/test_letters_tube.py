from datetime import timedelta
from unittest.mock import patch

from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from sgr_core.models import InstitutionalGoal, Period

from django.contrib.auth.models import User
from operaciones.models import Activity, Task, TubeEntry
from portal.tests.helpers import (
    DEMO_PASSWORD,
    TEST_STORAGES,
    ensure_roles,
    make_delegation,
    make_employee,
)


@override_settings(STORAGES=TEST_STORAGES)
class LettersTubeSecurityTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        roles = ensure_roles()
        cls.delegation = make_delegation("Centro", "LET01")
        cls.other = make_delegation("Rural", "LET02")
        cls.superadmin = User.objects.create_superuser(
            username="superadmin_letters",
            email="superadmin.letters@example.test",
            password=DEMO_PASSWORD,
        )
        cls.coordinator = make_employee(
            "coordinador_cartas",
            "10.000.601-3",
            cls.delegation,
            roles["ROL02"],
            first_name="Coordinadora",
            last_name="Cartas",
        )
        cls.coordinator.authorized_delegations.add(cls.delegation)
        cls.employee = make_employee(
            "funcionario_cartas",
            "10.000.602-1",
            cls.delegation,
            roles["ROL04"],
            first_name="Funcionario",
            last_name="Cartas",
        )
        cls.letter = TubeEntry.objects.create(
            delegation=cls.delegation,
            channel=TubeEntry.Channel.LETTERS,
            title="Reclamo ficticio de demostración",
            requester="Vecino Demo",
            letter_number="Reclamo",
            request_date="2026-11-10",
        )
        cls.other_letter = TubeEntry.objects.create(
            delegation=cls.other,
            channel=TubeEntry.Channel.LETTERS,
            title="Felicitación de otra delegación",
            requester="Vecina Demo",
            letter_number="Felicitación",
            request_date="2026-11-11",
        )

    def login(self, employee):
        self.client.force_login(employee.user)

    def test_solo_administrador_accede_al_tubo_de_cartas(self):
        self.client.force_login(self.superadmin)
        self.assertEqual(self.client.get(reverse("letters_tube")).status_code, 200)
        filtered = self.client.get(reverse("letters_tube"), {"delegacion": self.delegation.pk})
        self.assertContains(filtered, "Reclamo ficticio")
        self.assertNotContains(filtered, "otra delegación")
        self.login(self.coordinator)
        self.assertEqual(self.client.get(reverse("letters_tube")).status_code, 403)
        self.assertEqual(self.client.get(reverse("tube_detail", args=[self.letter.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("letters_tube_create"), {}).status_code, 403)

    def test_funcionario_no_accede_al_listado_ni_detalle_de_cartas(self):
        self.login(self.employee)
        self.assertEqual(self.client.get(reverse("letters_tube")).status_code, 403)
        self.assertEqual(self.client.get(reverse("tube_detail", args=[self.letter.pk])).status_code, 404)

    def test_cartas_vencidas_aparecen_antes(self):
        overdue = TubeEntry.objects.create(
            delegation=self.delegation,
            channel=TubeEntry.Channel.LETTERS,
            title="Carta atrasada",
            requester="Vecino atrasado",
            request_date="2026-11-01",
            due_date="2026-11-05",
        )
        normal = TubeEntry.objects.create(
            delegation=self.delegation,
            channel=TubeEntry.Channel.LETTERS,
            title="Carta vigente",
            requester="Vecino vigente",
            request_date="2026-12-01",
            due_date="2027-01-15",
        )
        self.client.force_login(self.superadmin)
        from datetime import date

        with patch("portal.tubes_views.timezone.localdate", return_value=date(2026, 12, 13)):
            response = self.client.get(reverse("letters_tube"))
        ids = [entry.pk for entry in response.context["entries"].object_list]
        self.assertLess(ids.index(overdue.pk), ids.index(normal.pk))

    def test_seguimiento_es_visible_en_agenda_sin_exponer_la_carta(self):
        today = timezone.localdate()
        period = Period.objects.create(name="Trimestre de seguimiento", quarter=4,
                                      start_date=today - timedelta(days=60), end_date=today + timedelta(days=30))
        goal = InstitutionalGoal.objects.create(name="Meta territorial", period=period, delegation=self.delegation)
        self.client.force_login(self.superadmin)
        url = reverse("tube_follow_up", args=[self.letter.pk])
        fields = {"title": "Entregar respuesta", "description": "Verificar entrega", "goal": goal.pk,
                  "assigned_to": self.employee.pk, "due_date": today.isoformat()}
        self.assertEqual(self.client.post(url, fields).status_code, 302)
        self.assertEqual(self.client.post(url, fields).status_code, 302)
        self.letter.refresh_from_db()
        self.assertEqual(Task.objects.filter(title=fields["title"]).count(), 1)
        self.assertEqual(self.letter.source_task.assigned_to, self.employee)
        self.login(self.employee)
        web = self.client.get(reverse("tasks"))
        self.assertContains(web, fields["title"])
        self.assertNotContains(web, self.letter.title)
        self.assertNotContains(web, "Crear y asignar compromiso")
        self.assertEqual(self.client.post(reverse("task_create"), fields).status_code, 403)
        token = self.client.post("/api/v1/auth/login/", {
            "username": self.employee.user.username, "password": DEMO_PASSWORD,
        }, content_type="application/json").json()["token"]
        headers = {"Authorization": f"Bearer {token}"}
        self.assertEqual(self.client.get(f"/api/v1/compromisos/{self.letter.pk}/", headers=headers).status_code, 404)
        legacy = Task.objects.create(goal=goal, title="Tarea anterior sin tubo", assigned_to=self.employee,
                                     due_date=today - timedelta(days=2))
        Activity.objects.create(task=legacy, name="Revisión anterior", execution_date=today)
        mobile = self.client.get("/api/v1/agenda/", headers=headers).json()["results"]
        self.assertEqual([entry["title"] for entry in mobile], [legacy.title, fields["title"]])
        legacy_detail = self.client.get(f"/api/v1/agenda/tareas/{legacy.pk}/", headers=headers).json()
        self.assertEqual(legacy_detail["actividades"][0]["name"], "Revisión anterior")
        self.assertTrue(legacy_detail["puede_subir_evidencia"])
        detail = self.client.get(f"/api/v1/agenda/{self.letter.pk}/", headers=headers).json()
        self.assertEqual(detail["title"], fields["title"])
        self.assertEqual(detail["notes"], fields["description"])
        for private in ("historial", "comentarios", "requester", "letter_number"):
            self.assertNotIn(private, detail)

    def test_api_de_compromisos_no_incluye_cartas(self):
        self.client.force_login(self.coordinator.user)
        login = self.client.post(
            "/api/v1/auth/login/",
            {"username": self.coordinator.user.username, "password": DEMO_PASSWORD},
            content_type="application/json",
        )
        token = login.json()["token"]
        response = self.client.get(
            "/api/v1/compromisos/",
            HTTP_AUTHORIZATION=f"Bearer {token}",
        )
        self.assertEqual(response.status_code, 200)
        ids = [item["id"] for item in response.json()["results"]]
        self.assertNotIn(self.letter.pk, ids)
        self.assertNotIn(self.other_letter.pk, ids)
