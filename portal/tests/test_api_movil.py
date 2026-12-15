"""Pruebas del contrato y controles de seguridad de la API móvil."""

import json
import time
from datetime import date, timedelta
from io import BytesIO
import shutil
import tempfile

from django.contrib.sessions.models import Session
from django.core.cache import caches
from django.core.files.uploadedfile import SimpleUploadedFile
from django.http import Http404
from django.test import Client, RequestFactory, TestCase, override_settings
from django.contrib.auth.models import AnonymousUser
from django.utils import timezone
from PIL import Image

from operaciones.models import Activity, Evidence, Notice, Task, TubeEntry
from portal.tests.helpers import (
    DEMO_PASSWORD,
    ensure_roles,
    make_delegation,
    make_employee,
)
from portal.tests.utils import TEST_STORAGES
from portal.media_views import protected_evidence_media
from sgr_core.models import InstitutionalGoal, Period

login_lockout_cache = caches["login_lockout"]
MEDIA_TMP = tempfile.mkdtemp(prefix="sgr_api_movil_media_")


def png_upload(name="evidencia.png"):
    buffer = BytesIO()
    Image.new("RGB", (2, 2), color="red").save(buffer, format="PNG")
    return SimpleUploadedFile(name, buffer.getvalue(), content_type="image/png")


@override_settings(STORAGES=TEST_STORAGES)
class ApiMovilAuthenticationTests(TestCase):
    def setUp(self):
        login_lockout_cache.clear()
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
        self.assertEqual(response.json()["user"]["delegation"], "Centro")

    def test_avisos_movil_solo_incluye_los_visibles_para_la_cuenta(self):
        other = make_employee(
            "otro_avisos", "33.333.333-3", self.employee.delegation, self.employee.role,
        )
        Notice.objects.create(title="Municipal")
        Notice.objects.create(title="Delegación", delegation=self.employee.delegation)
        Notice.objects.create(title="Personal", recipient=self.employee.user)
        Notice.objects.create(title="Ajeno", recipient=other.user)
        self.assertEqual(self.client.get("/api/v1/avisos/").status_code, 401)
        response = self.client.get("/api/v1/avisos/", HTTP_AUTHORIZATION=f"Bearer {self.login()}")
        self.assertEqual(response.status_code, 200)
        self.assertCountEqual(
            [notice["title"] for notice in response.json()["results"]],
            ["Municipal", "Delegación", "Personal"],
        )

    def test_bearer_invalido_retorna_no_autenticado(self):
        response = self.client.get(
            "/api/v1/auth/user/",
            HTTP_AUTHORIZATION="Bearer token-invalido",
        )

        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()["code"], "no_autenticado")

    def test_cookie_de_sesion_no_autentica_endpoints_api(self):
        self.client.force_login(self.employee.user)

        for method, url, data in (
            ("get", "/api/v1/auth/user/", None),
            ("post", "/api/v1/auth/logout/", {}),
            ("get", "/api/v1/compromisos/", None),
            ("get", "/api/v1/compromisos/1/", None),
            ("post", "/api/v1/auth/cambiar-clave/", {}),
            ("post", "/api/v1/compromisos/1/cerrar/", {}),
            ("post", "/api/v1/compromisos/1/evidencia/", {}),
            ("get", "/api/v1/compromisos/1/foto/", None),
            ("get", "/api/v1/compromisos/1/evidencias/1/", None),
        ):
            with self.subTest(url=url):
                response = getattr(self.client, method)(url, data or {})
                self.assertEqual(response.status_code, 401)
                self.assertEqual(response.json()["code"], "no_autenticado")

        response = self.client.get(
            "/api/v1/auth/user/",
            HTTP_AUTHORIZATION="Bearer token-invalido",
        )
        self.assertEqual(response.status_code, 401)

    def test_token_expirado_retorna_401(self):
        token = self.login()
        self.client.cookies.clear()
        Session.objects.filter(session_key=token).update(
            expire_date=timezone.now() - timedelta(seconds=1),
        )

        response = self.client.get(
            "/api/v1/auth/user/",
            HTTP_AUTHORIZATION=f"Bearer {token}",
        )

        self.assertEqual(response.status_code, 401)

    def test_logout_revoca_token(self):
        token = self.login()
        self.client.cookies.clear()

        response = self.client.post(
            "/api/v1/auth/logout/",
            HTTP_AUTHORIZATION=f"Bearer {token}",
        )
        self.assertEqual(response.status_code, 200)

        response = self.client.get(
            "/api/v1/auth/user/",
            HTTP_AUTHORIZATION=f"Bearer {token}",
        )
        self.assertEqual(response.status_code, 401)

    def test_cambio_clave_entrega_token_nuevo_y_revoca_anterior(self):
        token = self.login()
        self.client.cookies.clear()

        response = self.client.post(
            "/api/v1/auth/cambiar-clave/",
            {
                "clave_actual": DEMO_PASSWORD,
                "nueva_clave": "NuevaClave2026!",
                "confirmar_clave": "NuevaClave2026!",
            },
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {token}",
        )

        self.assertEqual(response.status_code, 200)
        new_token = response.json()["token"]
        self.assertNotEqual(new_token, token)
        self.assertEqual(
            self.client.get(
                "/api/v1/auth/user/",
                HTTP_AUTHORIZATION=f"Bearer {token}",
            ).status_code,
            401,
        )
        self.assertEqual(
            self.client.get(
                "/api/v1/auth/user/",
                HTTP_AUTHORIZATION=f"Bearer {new_token}",
            ).status_code,
            200,
        )

    def test_login_no_revela_cuenta_inexistente_o_inactiva(self):
        inactive = make_employee(
            "api_inactivo",
            "33.333.333-3",
            self.employee.delegation,
            self.employee.role,
            email="api_inactivo@example.test",
        )
        inactive.user.is_active = False
        inactive.user.save(update_fields=["is_active"])

        responses = []
        for username, password in (
            ("no_existe", DEMO_PASSWORD),
            ("api_inactivo", DEMO_PASSWORD),
            ("api_movil", "clave-incorrecta"),
        ):
            login_lockout_cache.clear()
            responses.append(self.client.post(
                "/api/v1/auth/login/",
                {"username": username, "password": password},
                content_type="application/json",
            ))

        self.assertEqual(
            [(response.status_code, response.json()["code"], response.json()["message"])
             for response in responses],
            [(401, "credenciales_invalidas", "El usuario o la contraseña no son correctos.")] * 3,
        )

    def test_bloqueo_compartido_entre_login_web_y_movil_y_recuperacion(self):
        from unittest.mock import patch
        from django.urls import reverse

        with patch("portal.login_lockout.LOGIN_LOCKOUT_WINDOW", 1):
            for _ in range(4):
                self.client.post(reverse("login"), {
                    "username": "api_movil",
                    "password": "clave-incorrecta",
                })

            response = self.client.post(
                "/api/v1/auth/login/",
                {"username": "api_movil@example.test", "password": "clave-incorrecta"},
                content_type="application/json",
            )
            self.assertEqual(response.status_code, 429)

            response = self.client.post(
                "/api/v1/auth/login/",
                {"username": "api_movil", "password": DEMO_PASSWORD},
                content_type="application/json",
            )
            self.assertEqual(response.status_code, 429)

            time.sleep(1.1)
            response = self.client.post(
                "/api/v1/auth/login/",
                {"username": "api_movil", "password": DEMO_PASSWORD},
                content_type="application/json",
            )
            self.assertEqual(response.status_code, 200)


@override_settings(STORAGES=TEST_STORAGES, MEDIA_ROOT=MEDIA_TMP)
class ApiMovilEvidenceTests(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.addClassCleanup(shutil.rmtree, MEDIA_TMP, ignore_errors=True)

    def setUp(self):
        roles = ensure_roles()
        delegation = make_delegation("Norte", "NOR")
        self.employee = make_employee(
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
            assigned_to=self.employee,
        )
        self.entry = TubeEntry.objects.create(
            delegation=delegation,
            title="Visita territorial",
            requester="Vecina",
            request_date=date(2026, 2, 1),
            responsible=self.employee,
            source_task=task,
        )
        activity = Activity.objects.create(
            task=task,
            name="Visita al sector",
            execution_date=date(2026, 2, 2),
        )
        self.evidence = Evidence.objects.create(
            activity=activity,
            submitted_by=self.employee,
            file=png_upload("visita.png"),
            review_status="approved",
            is_validated=True,
        )

        response = self.client.post(
            "/api/v1/auth/login/",
            {"username": "api_evidencia", "password": DEMO_PASSWORD},
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        self.token = response.json()["token"]

    def test_agenda_ofrece_camara_para_tub_y_tar_sin_actividades(self):
        goal = self.entry.source_task.goal
        task = Task.objects.create(
            goal=goal, title="Tarea nueva", due_date=goal.period.end_date, assigned_to=self.employee,
        )
        entry = TubeEntry.objects.create(
            source_task=task, delegation=task.goal.delegation, responsible=self.employee,
            title=task.title, requester="Agenda municipal", request_date=goal.period.start_date,
        )
        unlinked = Task.objects.create(
            goal=goal, title="Tarea anterior sin tubo", due_date=goal.period.end_date, assigned_to=self.employee,
        )
        auth = {"HTTP_AUTHORIZATION": f"Bearer {self.token}"}
        lista = self.client.get("/api/v1/agenda/", {"periodo": goal.period_id}, **auth).json()["results"]
        for code, path in [(entry.code, str(entry.pk)), (unlinked.code, f"tareas/{unlinked.pk}")]:
            with self.subTest(code=code):
                row = next(row for row in lista if row["code"] == code)
                self.assertFalse(row["tiene_actividades"])
                self.assertTrue(row["puede_adjuntar_foto"])
                detail = self.client.get(f"/api/v1/agenda/{path}/", **auth).json()
                self.assertEqual(detail["actividades"], [])
                self.assertTrue(detail["puede_adjuntar_foto"])
                self.assertIn("alta_actividad", detail)

    def test_alta_con_foto_es_atomica_y_reintento_devuelve_la_misma_evidencia(self):
        task = Task.objects.create(
            goal=self.entry.source_task.goal, title="Inspección fotográfica",
            due_date=self.entry.source_task.due_date, assigned_to=self.employee,
        )
        url = f"/api/v1/agenda/tareas/{task.pk}/evidencia/"
        auth = {"HTTP_AUTHORIZATION": f"Bearer {self.token}"}
        fields = {"name": "Visita", "execution_date": timezone.localdate().isoformat()}
        key = "a" * 32
        payload = {"actividad_nueva": json.dumps(fields), "envio_id": key}

        invalid = self.client.post(url, {**payload, "foto": SimpleUploadedFile("no.png", b"texto")}, **auth)
        self.assertEqual(invalid.status_code, 400)
        self.assertFalse(task.activities.exists())
        invalid = self.client.post(url, {
            **payload, "actividad_nueva": json.dumps({**fields, "name": ""}), "foto": png_upload(),
        }, **auth)
        self.assertEqual(invalid.status_code, 400)
        self.assertFalse(task.activities.exists())

        first = self.client.post(url, {**payload, "foto": png_upload()}, **auth)
        self.assertEqual(first.status_code, 200, first.content)
        replay = self.client.post(url, {**payload, "foto": png_upload()}, **auth)
        self.assertEqual(replay.status_code, 200, replay.content)
        self.assertEqual(replay.json()["evidencia_id"], first.json()["evidencia_id"])
        activity = task.activities.get()
        evidence = activity.evidences.get()
        self.assertEqual(evidence.review_status, Evidence._meta.get_field("review_status").get_default())
        self.assertFalse(evidence.is_validated)
        self.assertIsNone(activity.approved_on)
        task.refresh_from_db()
        self.assertEqual(task.status, "En Progreso")
        self.assertEqual(task.tube_entry.status, TubeEntry.Status.IN_PROGRESS)

    def test_adjuntar_a_actividad_existente_preserva_permisos_y_cierre(self):
        auth = {"HTTP_AUTHORIZATION": f"Bearer {self.token}"}
        task = self.entry.source_task
        activity = Activity.objects.create(task=task, name="Otra visita", execution_date=timezone.localdate())
        url = f"/api/v1/agenda/{self.entry.pk}/evidencia/"
        fields = {"actividad_id": activity.pk, "envio_id": "b" * 32}
        self.assertEqual(self.client.post(url, {**fields, "foto": png_upload()}, **auth).status_code, 200)
        self.assertEqual(activity.evidences.count(), 1)
        self.assertEqual(self.client.post(url, {**fields, "envio_id": "c" * 32, "foto": png_upload()}, **auth).status_code, 409)
        task.status = "Completada"
        task.save(update_fields=["status"])
        detail = self.client.get(f"/api/v1/agenda/{self.entry.pk}/", **auth).json()
        self.assertFalse(detail["puede_adjuntar_foto"])
        self.assertTrue(detail["motivo_no_adjuntar_foto"])
        self.assertEqual(self.client.post(url, {**fields, "envio_id": "d" * 32, "foto": png_upload()}, **auth).status_code, 409)
        other = make_employee("otro_fotografo", "21.111.111-1", self.employee.delegation, self.employee.role)
        task.assigned_to = other
        task.save(update_fields=["assigned_to"])
        result = self.client.post(f"/api/v1/agenda/tareas/{task.pk}/evidencia/", {**fields, "foto": png_upload()}, **auth)
        self.assertIn(result.status_code, (403, 404))
        self.assertEqual(activity.evidences.count(), 1)

    def test_alta_con_foto_rechaza_fecha_en_periodo_cerrado(self):
        today = timezone.localdate()
        Period.objects.create(
            name="Fecha de ejecución cerrada", start_date=today, end_date=today,
            quarter=(today.month - 1) // 3 + 1, status="Cerrado",
        )
        task = self.entry.source_task
        previous = task.activities.count()
        result = self.client.post(f"/api/v1/agenda/{self.entry.pk}/evidencia/", {
            "actividad_nueva": json.dumps({"name": "Visita", "execution_date": today.isoformat()}),
            "envio_id": "e" * 32,
            "foto": png_upload(),
        }, HTTP_AUTHORIZATION=f"Bearer {self.token}")
        self.assertEqual(result.status_code, 400)
        self.assertIn("período cerrado", result.json()["message"])
        self.assertEqual(task.activities.count(), previous)

    def test_alta_movil_y_cierre(self):
        from django.utils import timezone
        task = self.entry.source_task
        url = f"/api/v1/agenda/tareas/{task.pk}/actividades/"
        auth = {"HTTP_AUTHORIZATION": f"Bearer {self.token}", "content_type": "application/json"}
        detail = self.client.get(f"/api/v1/agenda/{self.entry.pk}/", HTTP_AUTHORIZATION=f"Bearer {self.token}")
        self.assertEqual(detail.json()["alta_actividad"]["task"], task.pk)
        body = {"name": "Recorrido vecinal", "execution_date": timezone.localdate().isoformat()}
        self.assertEqual(self.client.post(url, body, content_type="application/json").status_code, 401)
        self.assertEqual(self.client.post(url, {**body, "name": ""}, **auth).status_code, 400)
        res = self.client.post(url, body, **auth)
        self.assertEqual(res.status_code, 200, res.content)
        self.assertTrue(task.activities.filter(pk=res.json()["actividad_id"]).exists())
        task.status = "Completada"
        task.save()
        self.assertEqual(self.client.post(url, body, **auth).status_code, 409)

    def test_resumen_agenda_conserva_el_total_del_periodo_al_filtrar(self):
        task = self.entry.source_task
        Task.objects.create(goal=task.goal, assigned_to=self.employee, title="Pendiente sin tubo",
                            due_date=task.due_date, status="Pendiente")
        Task.objects.create(goal=task.goal, assigned_to=self.employee, title="Terminada sin tubo",
                            due_date=task.due_date, status="Completada")
        params = {"periodo": task.goal.period_id, "busca": "sin coincidencia", "estado": "in_progress"}
        response = self.client.get("/api/v1/agenda/", params, HTTP_AUTHORIZATION=f"Bearer {self.token}")
        self.assertEqual(response.status_code, 200, response.content)
        data = response.json()
        self.assertEqual(data["results"], [])
        self.assertEqual(data["periodo"], task.goal.period_id)
        self.assertEqual(data["resumen"], {"pendientes": 2, "en_proceso": 0, "realizados": 1})
        response = self.client.get(
            "/api/v1/agenda/", {"periodo": task.goal.period_id, "estado": "por_gestionar"},
            HTTP_AUTHORIZATION=f"Bearer {self.token}",
        )
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()["total"], 2)

    def test_detalle_incluye_evidencias_de_actividades(self):
        response = self.client.get(
            f"/api/v1/compromisos/{self.entry.pk}/",
            HTTP_AUTHORIZATION=f"Bearer {self.token}",
        )

        self.assertEqual(response.status_code, 200)
        evidence = response.json()["actividades"][0]["evidencias"][0]
        self.assertEqual(evidence["id"], self.evidence.pk)
        self.assertEqual(
            evidence["file_url"],
            f"/api/v1/compromisos/{self.entry.pk}/evidencias/{self.evidence.pk}/",
        )
        self.assertTrue(evidence["is_validated"])
        self.assertEqual(evidence["review_status"], "approved")
        self.assertEqual(evidence["review_status_label"], "Aprobada")
        self.assertEqual(response.json()["actividades"][0]["status_label"], "Ingresada")

        file_response = self.client.get(
            evidence["file_url"],
            HTTP_AUTHORIZATION=f"Bearer {self.token}",
        )
        self.assertEqual(file_response.status_code, 200)
        self.assertEqual(file_response["Content-Type"], "image/png")

        request = RequestFactory().get(self.evidence.file.url)
        request.user = AnonymousUser()
        request.session = {}
        with self.assertRaises(Http404):
            protected_evidence_media(request, self.evidence.file.name)

        request.user = self.employee.user
        response = protected_evidence_media(request, self.evidence.file.name)
        self.assertEqual(response.status_code, 200)

    @override_settings(DEBUG=False)
    def test_media_directa_exige_sesion_y_alcance_delegacional(self):
        url = self.evidence.file.url
        anonymous_response = Client().get(url)
        self.assertEqual(anonymous_response.status_code, 404)

        authorized_response = self.client.get(url)
        self.assertEqual(authorized_response.status_code, 200)
        self.assertEqual(authorized_response["Cache-Control"], "private, no-store")

        other_delegation = make_delegation("Sur", "SUR")
        outsider = make_employee(
            "api_evidencia_fuera",
            "55.555.555-5",
            other_delegation,
            self.employee.role,
            email="api_evidencia_fuera@example.test",
        )
        outsider_client = Client()
        outsider_client.force_login(outsider.user)
        outsider_response = outsider_client.get(url)
        self.assertEqual(outsider_response.status_code, 404)

    def test_funcionario_no_puede_subir_evidencia_a_tarea_de_otro(self):
        otro = make_employee(
            "api_otro_funcionario",
            "44.444.444-4",
            self.employee.delegation,
            self.employee.role,
            email="api_otro@example.test",
        )
        self.entry.source_task.assigned_to = otro
        self.entry.source_task.save(update_fields=["assigned_to"])

        for route in ("agenda", "compromisos"):
            with self.subTest(route=route):
                listed = self.client.get(f"/api/v1/{route}/", HTTP_AUTHORIZATION=f"Bearer {self.token}")
                self.assertNotIn(self.entry.pk, [row["id"] for row in listed.json()["results"]])
                detail = self.client.get(f"/api/v1/{route}/{self.entry.pk}/", HTTP_AUTHORIZATION=f"Bearer {self.token}")
                self.assertEqual(detail.status_code, 404)

        response = self.client.post(
            f"/api/v1/compromisos/{self.entry.pk}/evidencia/",
            {"actividad_id": self.evidence.activity_id, "foto": png_upload()},
            HTTP_AUTHORIZATION=f"Bearer {self.token}",
        )

        self.assertEqual(response.status_code, 404)
        self.assertEqual(Evidence.objects.filter(activity=self.evidence.activity).count(), 1)

    def test_carga_rechaza_archivo_invalido_y_mayor_a_dos_mib(self):
        for upload in (
            SimpleUploadedFile("evidencia.txt", b"no es una imagen", content_type="text/plain"),
            SimpleUploadedFile("falsa.png", b"no es una imagen", content_type="image/png"),
        ):
            response = self.client.post(
                f"/api/v1/compromisos/{self.entry.pk}/evidencia/",
                {"actividad_id": self.evidence.activity_id, "foto": upload},
                HTTP_AUTHORIZATION=f"Bearer {self.token}",
            )
            self.assertEqual(response.status_code, 400)
            self.assertIn("foto", response.json()["errors"])

        large = SimpleUploadedFile(
            "evidencia.png",
            b"x" * (2 * 1024 * 1024 + 1),
            content_type="image/png",
        )
        response = self.client.post(
            f"/api/v1/compromisos/{self.entry.pk}/evidencia/",
            {"actividad_id": self.evidence.activity_id, "foto": large},
            HTTP_AUTHORIZATION=f"Bearer {self.token}",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("foto", response.json()["errors"])

    def test_funcionario_asignado_puede_subir_evidencia_valida(self):
        activity = Activity.objects.create(
            task=self.entry.source_task,
            name="Inspección de luminarias",
            execution_date=date(2026, 2, 3),
        )
        response = self.client.post(
            f"/api/v1/compromisos/{self.entry.pk}/evidencia/",
            {"actividad_id": activity.pk, "foto": png_upload("nueva.png")},
            HTTP_AUTHORIZATION=f"Bearer {self.token}",
        )

        self.assertEqual(response.status_code, 200)
        nueva = Evidence.objects.get(pk=response.json()["evidencia_id"])
        self.assertEqual(nueva.submitted_by, self.employee)
        activity.refresh_from_db()
        self.entry.source_task.refresh_from_db()
        self.entry.refresh_from_db()
        self.assertEqual(activity.status, Activity.Status.IN_PROGRESS)
        self.assertEqual(self.entry.source_task.status, "En Progreso")
        self.assertEqual(self.entry.status, TubeEntry.Status.IN_PROGRESS)

    def test_carga_rechaza_duplicar_evidencia_aprobada(self):
        response = self.client.post(
            f"/api/v1/compromisos/{self.entry.pk}/evidencia/",
            {"actividad_id": self.evidence.activity_id, "foto": png_upload("duplicada.png")},
            HTTP_AUTHORIZATION=f"Bearer {self.token}",
        )

        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()["code"], "evidencia_duplicada")
        self.assertEqual(Evidence.objects.filter(activity=self.evidence.activity).count(), 1)


@override_settings(STORAGES=TEST_STORAGES)
class ApiMovilAuthorizationTests(TestCase):
    def setUp(self):
        login_lockout_cache.clear()
        roles = ensure_roles()
        self.allowed_delegation = make_delegation("Centro API", "API-CEN")
        self.other_delegation = make_delegation("Norte API", "API-NOR")
        self.coordinator = make_employee(
            "api_coordinador",
            "55.555.555-5",
            self.allowed_delegation,
            roles["ROL02"],
            email="api_coordinador@example.test",
        )
        self.coordinator.authorized_delegations.add(self.allowed_delegation)

        period = Period.objects.create(
            name="Período API",
            start_date=date(2026, 1, 1),
            end_date=date(2026, 12, 31),
            quarter=1,
        )
        goal = InstitutionalGoal.objects.create(
            name="Meta API",
            period=period,
            delegation=self.other_delegation,
        )
        task = Task.objects.create(
            goal=goal,
            title="Tarea fuera de alcance",
            due_date=date(2026, 12, 15),
        )
        self.other_entry = TubeEntry.objects.create(
            delegation=self.other_delegation,
            title="Compromiso fuera de alcance",
            requester="Prueba",
            request_date=date(2026, 12, 1),
            source_task=task,
        )

        response = self.client.post(
            "/api/v1/auth/login/",
            {"username": "api_coordinador", "password": DEMO_PASSWORD},
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        self.token = response.json()["token"]
        self.client.cookies.clear()

    def test_coordinador_no_lista_ni_consulta_tareas_de_otra_delegacion(self):
        response = self.client.get(
            "/api/v1/compromisos/",
            HTTP_AUTHORIZATION=f"Bearer {self.token}",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["results"], [])

        response = self.client.get(
            f"/api/v1/compromisos/{self.other_entry.pk}/",
            HTTP_AUTHORIZATION=f"Bearer {self.token}",
        )
        self.assertEqual(response.status_code, 404)


@override_settings(STORAGES=TEST_STORAGES)
class ApiMovilCloseTests(TestCase):
    def setUp(self):
        login_lockout_cache.clear()
        roles = ensure_roles()
        delegation = make_delegation("Sur API", "API-SUR")
        self.employee = make_employee(
            "api_delegado",
            "66.666.666-6",
            delegation,
            roles["ROL03"],
            email="api_delegado@example.test",
        )
        self.entry = TubeEntry.objects.create(
            delegation=delegation,
            title="Compromiso cerrable",
            requester="Prueba",
            request_date=date(2026, 12, 1),
            responsible=self.employee,
        )
        response = self.client.post(
            "/api/v1/auth/login/",
            {"username": "api_delegado", "password": DEMO_PASSWORD},
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        self.token = response.json()["token"]
        self.client.cookies.clear()

    def test_usuario_autorizado_cierra_compromiso_con_codigo_y_foto(self):
        response = self.client.post(
            f"/api/v1/compromisos/{self.entry.pk}/cerrar/",
            {"codigo": self.entry.verification_code, "foto": png_upload("cierre.png")},
            HTTP_AUTHORIZATION=f"Bearer {self.token}",
        )

        self.assertEqual(response.status_code, 200)
        self.entry.refresh_from_db()
        self.assertEqual(self.entry.status, TubeEntry.Status.DONE)
        self.assertTrue(self.entry.proof_image)
