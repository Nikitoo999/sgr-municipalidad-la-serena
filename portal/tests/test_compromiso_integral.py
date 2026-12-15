from datetime import date, timedelta
from io import BytesIO
import shutil
import tempfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from operaciones.calculos import logrado_por_item
from operaciones.models import Activity, Evidence, ReviewStatus, Task, TubeEntry, TubeStatusChange
from portal.tests.helpers import (
    DEMO_PASSWORD,
    TEST_STORAGES,
    ensure_roles,
    make_delegation,
    make_employee,
)
from sgr_core.models import (
    InstitutionalGoal,
    Period,
    Position,
    PositionItemGoal,
    ProjectItem,
)

MEDIA_TMP = tempfile.mkdtemp(prefix="sgr_compromiso_integral_")


def png_upload(name="evidencia.png"):
    buffer = BytesIO()
    Image.new("RGB", (4, 4), color="#27804a").save(buffer, format="PNG")
    return SimpleUploadedFile(name, buffer.getvalue(), content_type="image/png")


def current_quarter():
    today = timezone.localdate()
    quarter = (today.month - 1) // 3 + 1
    first_month = (quarter - 1) * 3 + 1
    start = date(today.year, first_month, 1)
    if first_month == 10:
        end = date(today.year, 12, 31)
    else:
        end = date(today.year, first_month + 3, 1) - timedelta(days=1)
    return today, quarter, start, end


@override_settings(STORAGES=TEST_STORAGES, MEDIA_ROOT=MEDIA_TMP)
class CompromisoIntegralTests(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.addClassCleanup(shutil.rmtree, MEDIA_TMP, ignore_errors=True)

    @classmethod
    def setUpTestData(cls):
        cls.roles = ensure_roles()
        today, quarter, start, end = current_quarter()
        cls.today, cls.period = today, Period.objects.create(
            name=f"Flujo integral T{quarter}",
            start_date=start,
            end_date=end,
            quarter=quarter,
        )
        cls.delegation = make_delegation("Centro", "INT01")
        cls.other_delegation = make_delegation("Las Compañías", "INT02")
        cls.goal = InstitutionalGoal.objects.create(
            name="Espacios públicos iluminados y seguros",
            period=cls.period,
            delegation=cls.delegation,
            weight="100.00",
        )
        cls.other_goal = InstitutionalGoal.objects.create(
            name="Gestión territorial norte",
            period=cls.period,
            delegation=cls.other_delegation,
            weight="100.00",
        )
        cls.coordinator = make_employee(
            "camila.ortega",
            "10.000.301-6",
            cls.delegation,
            cls.roles["ROL02"],
            first_name="Camila",
            last_name="Ortega Rivas",
        )
        cls.coordinator.authorized_delegations.add(cls.delegation)
        cls.delegate = make_employee(
            "andres.munoz",
            "10.000.302-4",
            cls.delegation,
            cls.roles["ROL03"],
            first_name="Andrés",
            last_name="Muñoz Vidal",
        )
        cls.employee = make_employee(
            "valentina.soto",
            "10.000.303-2",
            cls.delegation,
            cls.roles["ROL04"],
            first_name="Valentina",
            last_name="Soto Araya",
        )
        cls.outside_employee = make_employee(
            "nicolas.rojas",
            "10.000.304-0",
            cls.other_delegation,
            cls.roles["ROL04"],
            first_name="Nicolás",
            last_name="Rojas Fuentes",
        )
        cls.position = Position.objects.create(code="CAR91", name="Gestión territorial")
        cls.item = ProjectItem.objects.create(
            code="ITM901",
            name="Inspecciones preventivas",
            requires_contact=False,
        )
        cls.employee.position = cls.position
        cls.employee.save(update_fields=["position"])
        PositionItemGoal.objects.create(
            position=cls.position,
            item=cls.item,
            period=cls.period,
            weight="100.00",
            target_value="8.00",
        )

    def crear_compromiso_desde_portal(self):
        due_date = min(self.period.end_date, self.today + timedelta(days=5))
        self.client.force_login(self.delegate.user)
        response = self.client.post(reverse("task_create"), {
            "title": "Mejoramiento de luminarias en la plaza del sector Centro",
            "description": "Inspeccionar los equipos y coordinar su reposición.",
            "goal": self.goal.pk,
            "due_date": due_date.isoformat(),
            "assigned_to": self.employee.pk,
        }, follow=True)
        self.assertEqual(response.status_code, 200)

        task = Task.objects.get(title="Mejoramiento de luminarias en la plaza del sector Centro")
        response = self.client.post(reverse("activity_create", args=[task.pk]), {
            "name": "Inspección de luminarias y registro del trabajo",
            "execution_date": self.today.isoformat(),
            "item": self.item.pk,
        }, follow=True)
        self.assertEqual(response.status_code, 200)
        activity = task.activities.get()
        entry = TubeEntry.objects.get(source_task=task)
        return task, activity, entry

    def obtener_token_movil(self, employee):
        response = self.client.post(
            "/api/v1/auth/login/",
            {"username": employee.user.username, "password": DEMO_PASSWORD},
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        self.client.cookies.clear()
        return response.json()["token"]

    def subir_desde_movil(self, entry, activity, token, filename):
        return self.client.post(
            f"/api/v1/compromisos/{entry.pk}/evidencia/",
            {"actividad_id": activity.pk, "foto": png_upload(filename)},
            HTTP_AUTHORIZATION=f"Bearer {token}",
        )

    def test_flujo_web_movil_rechazo_reenvio_aprobacion_y_metricas(self):
        task, activity, entry = self.crear_compromiso_desde_portal()
        self.assertEqual(task.assigned_to, self.employee)
        self.assertEqual(entry.status, TubeEntry.Status.PENDING)

        token = self.obtener_token_movil(self.employee)
        detail = self.client.get(
            f"/api/v1/compromisos/{entry.pk}/",
            HTTP_AUTHORIZATION=f"Bearer {token}",
        )
        self.assertEqual(detail.status_code, 200)
        activity_data = detail.json()["actividades"][0]
        self.assertEqual(activity_data["code"], activity.code)
        self.assertEqual(activity_data["status_label"], "Ingresada")

        uploaded = self.subir_desde_movil(entry, activity, token, "primera.png")
        self.assertEqual(uploaded.status_code, 200)
        self.assertEqual(
            self.subir_desde_movil(entry, activity, token, "duplicada.png").status_code,
            409,
        )
        task.refresh_from_db()
        activity.refresh_from_db()
        entry.refresh_from_db()
        self.assertEqual((task.status, activity.status, entry.status), (
            "En Progreso", Activity.Status.IN_PROGRESS, TubeEntry.Status.IN_PROGRESS,
        ))
        self.assertEqual(logrado_por_item(self.employee, self.period), {})

        self.client.force_login(self.coordinator.user)
        self.client.post(reverse("tube_close", args=[entry.pk]))
        entry.refresh_from_db()
        task.refresh_from_db()
        self.assertEqual((entry.status, task.status), (TubeEntry.Status.IN_PROGRESS, "En Progreso"))

        first_evidence = activity.evidences.get()
        response = self.client.post(reverse("evidence_validate", args=[first_evidence.pk]), {
            "decision": ReviewStatus.REJECTED,
            "notes": "La imagen no permite verificar la reparación.",
        })
        self.assertEqual(response.status_code, 302)
        first_evidence.refresh_from_db()
        activity.refresh_from_db()
        self.assertEqual(first_evidence.review_status, ReviewStatus.REJECTED)
        self.assertEqual(activity.status, Activity.Status.IN_PROGRESS)
        self.assertEqual(logrado_por_item(self.employee, self.period), {})

        resent = self.subir_desde_movil(entry, activity, token, "corregida.png")
        self.assertEqual(resent.status_code, 200)
        second_evidence = activity.evidences.order_by("-pk").first()
        self.assertNotEqual(first_evidence.pk, second_evidence.pk)
        self.client.force_login(self.coordinator.user)
        approved = self.client.post(reverse("evidence_validate", args=[second_evidence.pk]), {
            "decision": ReviewStatus.APPROVED,
            "code": activity.code,
        })
        self.assertEqual(approved.status_code, 302)

        second_evidence.refresh_from_db()
        activity.refresh_from_db()
        task.refresh_from_db()
        entry.refresh_from_db()
        self.assertTrue(second_evidence.is_validated)
        self.assertEqual(second_evidence.review_status, ReviewStatus.APPROVED)
        self.assertEqual(activity.status, Activity.Status.DONE)
        self.assertEqual((task.status, entry.status), ("En Progreso", TubeEntry.Status.IN_PROGRESS))
        self.assertEqual(logrado_por_item(self.employee, self.period), {self.item.pk: 1})
        self.assertEqual(
            self.subir_desde_movil(entry, activity, token, "despues-de-aprobar.png").status_code,
            409,
        )
        self.assertEqual(logrado_por_item(self.employee, self.period), {self.item.pk: 1})

        closed = self.client.post(reverse("tube_close", args=[entry.pk]))
        self.assertEqual(closed.status_code, 302)
        task.refresh_from_db()
        entry.refresh_from_db()
        self.assertEqual((task.status, entry.status), ("Completada", TubeEntry.Status.DONE))
        self.assertTrue(entry.proof_image.name.endswith(second_evidence.file.name.split("/")[-1]))
        self.assertTrue(entry.history.filter(kind=TubeStatusChange.Kind.CLOSED).exists())
        self.assertEqual(logrado_por_item(self.employee, self.period), {self.item.pk: 1})

    def test_coordinador_no_puede_revisar_evidencia_de_otra_delegacion(self):
        task = Task.objects.create(
            goal=self.other_goal,
            title="Inspección barrial norte",
            due_date=self.period.end_date,
            assigned_to=self.outside_employee,
        )
        activity = Activity.objects.create(
            task=task,
            name="Revisión de luminarias",
            execution_date=self.today,
        )
        evidence = Evidence.objects.create(
            activity=activity,
            submitted_by=self.outside_employee,
            file=png_upload("norte.png"),
        )
        self.client.force_login(self.coordinator.user)

        response = self.client.post(
            reverse("evidence_validate", args=[evidence.pk]),
            {"decision": ReviewStatus.APPROVED, "code": activity.code},
        )

        self.assertEqual(response.status_code, 404)
        evidence.refresh_from_db()
        self.assertEqual(evidence.review_status, ReviewStatus.PENDING)

    def test_funcionario_de_otra_delegacion_no_consulta_compromiso(self):
        _task, _activity, entry = self.crear_compromiso_desde_portal()
        token = self.obtener_token_movil(self.outside_employee)

        response = self.client.get(
            f"/api/v1/compromisos/{entry.pk}/",
            HTTP_AUTHORIZATION=f"Bearer {token}",
        )

        self.assertEqual(response.status_code, 404)
