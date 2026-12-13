from django.test import TestCase, override_settings
from django.urls import reverse

from django.contrib.auth.models import User
from operaciones.models import TubeEntry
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

    def test_administrador_y_coordinador_acceden_al_tubo_de_cartas(self):
        self.client.force_login(self.superadmin)
        self.assertEqual(self.client.get(reverse("letters_tube")).status_code, 200)
        self.client.force_login(self.coordinator.user)
        self.assertEqual(self.client.get(reverse("letters_tube")).status_code, 200)
        self.assertContains(self.client.get(reverse("letters_tube")), "Reclamo ficticio")
        self.assertNotContains(self.client.get(reverse("letters_tube")), "otra delegación")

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
        self.client.force_login(self.coordinator.user)
        response = self.client.get(reverse("letters_tube"))
        ids = [entry.pk for entry in response.context["entries"].object_list]
        self.assertLess(ids.index(overdue.pk), ids.index(normal.pk))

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
