import shutil
import tempfile
from datetime import date
from pathlib import Path

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from operaciones.models import Activity, Evidence, Task, TubeEntry
from .test_media_upload import png_file
from portal.tests.helpers import (
    DEMO_PASSWORD, TEST_STORAGES, ensure_roles, make_delegation, make_employee,
)
from sgr_core.models import InstitutionalGoal, Period

MEDIA_TMP = tempfile.mkdtemp(prefix="sgr_media_agenda_")


def pdf_file(name="respaldo.pdf"):
    return SimpleUploadedFile(name, b"%PDF-1.4\n" + b"0" * 1024, content_type="application/pdf")


@override_settings(STORAGES=TEST_STORAGES, MEDIA_ROOT=MEDIA_TMP)
class AgendaTests(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.addClassCleanup(shutil.rmtree, MEDIA_TMP, ignore_errors=True)

    @classmethod
    def setUpTestData(cls):
        cls.roles = ensure_roles()
        cls.d1 = make_delegation("Centro", "DEL01", color="#C62828")
        cls.d2 = make_delegation("Avenida del Mar", "DEL02", color="#1565C0")
        periodo = Period.objects.create(
            name="Trimestre Oct-Dic 2026",
            start_date=date(2026, 10, 1), end_date=date(2026, 12, 31), quarter=4,
        )
        g1 = InstitutionalGoal.objects.create(name="Meta Centro", weight=100, period=periodo, delegation=cls.d1)
        g2 = InstitutionalGoal.objects.create(name="Meta Av. del Mar", weight=100, period=periodo, delegation=cls.d2)

        User.objects.create_user(username="superadmin", password=DEMO_PASSWORD, is_superuser=True, is_staff=True)
        User.objects.create_user(username="superadmin2", password=DEMO_PASSWORD, is_superuser=True, is_staff=True)
        cls.ana = make_employee("ana", "10.000.001-1", cls.d1, cls.roles["ROL04"],
                                first_name="Ana", last_name="Pérez")
        cls.luis = make_employee("luis", "10.000.002-2", cls.d2, cls.roles["ROL04"],
                                first_name="Luis", last_name="Rojas")
        cls.coord = make_employee("coord", "10.000.003-3", cls.d1, cls.roles["ROL02"])
        cls.coord.authorized_delegations.set([cls.d1])

        cls.t1 = Task.objects.create(goal=g1, title="Operativo Centro", due_date=date(2026, 12, 1), assigned_to=cls.ana)
        cls.t2 = Task.objects.create(goal=g2, title="Operativo Mar", due_date=date(2026, 12, 1), assigned_to=cls.luis)
        cls.act = Activity.objects.create(task=cls.t1, name="Reunión", execution_date=date(2026, 11, 5))

    def login(self, username="superadmin"):
        self.client.login(username=username, password=DEMO_PASSWORD)

    # --- lista ---------------------------------------------------------
    def test_lista_muestra_codigo_de_tarea_y_actividades(self):
        self.login()
        resp = self.client.get(reverse("tasks"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, self.t1.code)
        self.assertContains(resp, "Reunión")

    # --- registrar actividad ------------------------------------------
    def test_registrar_actividad(self):
        self.login()
        resp = self.client.post(
            reverse("activity_create", args=[self.t1.pk]),
            {"name": "Visita a terreno", "execution_date": timezone.localdate().isoformat()},
        )
        self.assertEqual(resp.status_code, 302)
        nueva = Activity.objects.get(name="Visita a terreno")
        self.assertEqual(nueva.task, self.t1)
        self.assertEqual(nueva.status, Activity.Status.PENDING)

    def test_registrar_actividad_sin_permiso_es_403(self):
        self.login("coord")  # el coordinador solo tiene "ver" en tareas
        resp = self.client.post(
            reverse("activity_create", args=[self.t1.pk]),
            {"name": "No debería", "execution_date": "2026-11-10"},
        )
        self.assertEqual(resp.status_code, 403)
        self.assertFalse(Activity.objects.filter(name="No debería").exists())

    # --- evidencia -----------------------------------------------------
    def test_subir_evidencia_guarda_con_codigo_de_tarea(self):
        self.login("ana")
        self.client.post(reverse("evidence_create", args=[self.act.pk]), {"file": png_file()})
        evidencia = Evidence.objects.get(activity=self.act)
        self.assertTrue(evidencia.file.name.startswith(f"evidencias/{self.t1.code}/"))
        self.act.refresh_from_db()
        self.t1.refresh_from_db()
        entry = TubeEntry.objects.get(source_task=self.t1)
        self.assertEqual(self.act.status, Activity.Status.IN_PROGRESS)
        self.assertEqual(self.t1.status, "En Progreso")
        self.assertEqual(entry.status, TubeEntry.Status.IN_PROGRESS)
        self.client.logout()
        self.login("coord")
        response = self.client.post(reverse("evidence_validate", args=[evidencia.pk]) + "?modal=1",
                                    {"code": self.act.code})
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "portal/modal_done.html")
        self.act.refresh_from_db()
        self.assertEqual(self.act.status, Activity.Status.DONE)

    def test_subir_evidencia_rechaza_extension_no_permitida(self):
        self.login("ana")
        archivo = SimpleUploadedFile("notas.txt", b"hola", content_type="text/plain")
        self.client.post(reverse("evidence_create", args=[self.act.pk]), {"file": archivo})
        self.assertFalse(Evidence.objects.filter(activity=self.act).exists())
        self.act.refresh_from_db()
        self.assertEqual(self.act.status, Activity.Status.PENDING)

    def test_pdf_con_extension_jpg_no_persiste(self):
        self.login("ana")
        document = Path(__file__).with_name("fixtures") / "ev4-documento.pdf"
        upload = SimpleUploadedFile("respaldo.jpg", document.read_bytes(), content_type="image/jpeg")
        before = {path for path in Path(MEDIA_TMP).rglob("*") if path.is_file()}
        response = self.client.post(reverse("evidence_create", args=[self.act.pk]), {"file": upload}, follow=True)
        messages = [str(message) for message in response.context["messages"]]
        self.assertTrue(any("Envíe una imagen válida" in message for message in messages), messages)
        self.act.refresh_from_db()
        self.assertEqual(self.act.status, Activity.Status.PENDING)
        self.assertFalse(Evidence.objects.filter(activity=self.act).exists())
        self.assertEqual({path for path in Path(MEDIA_TMP).rglob("*") if path.is_file()}, before)

    def test_no_se_puede_subir_evidencia_a_otra_delegacion(self):
        otra = Activity.objects.create(task=self.t2, name="Ajena", execution_date=date(2026, 11, 6))
        self.login("coord")
        resp = self.client.post(reverse("evidence_create", args=[otra.pk]), {"file": pdf_file()})
        # El coordinador no tiene permiso de crear: se rechaza antes de buscar la actividad.
        self.assertIn(resp.status_code, (403, 404))
        self.assertFalse(Evidence.objects.filter(activity=otra).exists())

    # --- validación ----------------------------------------------------
    def test_validar_evidencia_registra_quien_y_cuando(self):
        evidencia = Evidence.objects.create(activity=self.act, file=png_file())
        self.login()
        resp = self.client.post(reverse("evidence_validate", args=[evidencia.pk]), {"code": self.act.code})
        self.assertEqual(resp.status_code, 302)
        evidencia.refresh_from_db()
        self.assertTrue(evidencia.is_validated)
        self.assertEqual(evidencia.validated_by.username, "superadmin")
        self.assertIsNotNone(evidencia.validated_at)

    def test_validar_dos_veces_no_cambia_quien_valido(self):
        evidencia = Evidence.objects.create(activity=self.act, file=png_file())
        self.login("superadmin")
        self.client.post(reverse("evidence_validate", args=[evidencia.pk]), {"code": self.act.code})
        self.client.logout()
        self.login("superadmin2")
        self.client.post(reverse("evidence_validate", args=[evidencia.pk]), {"code": self.act.code})
        evidencia.refresh_from_db()
        self.assertEqual(evidencia.validated_by.username, "superadmin")

    def test_validar_sin_permiso_es_403(self):
        evidencia = Evidence.objects.create(activity=self.act, file=png_file())
        self.login("ana")
        resp = self.client.post(reverse("evidence_validate", args=[evidencia.pk]), {"code": self.act.code})
        self.assertEqual(resp.status_code, 403)
        evidencia.refresh_from_db()
        self.assertFalse(evidencia.is_validated)

    def test_tubo_revision_parcial_rechazo_y_aprobacion_final(self):
        from operaciones.models import Notice
        segunda = Activity.objects.create(task=self.t1, name="Segunda", execution_date=self.act.execution_date)
        for act in (self.act, segunda):
            self.login("ana")
            self.client.post(reverse("evidence_create", args=[act.pk]), {"file": png_file()})
        entry = TubeEntry.objects.get(source_task=self.t1)
        self.login("coord")
        ev = self.act.evidences.get()
        self.client.post(reverse("evidence_validate", args=[ev.pk]), {"code": "incorrecto"})
        ev.refresh_from_db()
        self.assertFalse(ev.is_validated)
        self.client.post(reverse("evidence_validate", args=[ev.pk]), {"code": self.act.code})
        self.assertContains(self.client.get(reverse("tube_detail", args=[entry.pk])), "1 de 2 aprobadas")
        self.client.post(reverse("tube_close", args=[entry.pk]))
        entry.refresh_from_db()
        self.assertNotEqual(entry.status, "done")
        ev = segunda.evidences.get()
        self.client.post(reverse("evidence_validate", args=[ev.pk]), {"decision": "rejected", "notes": "Foto borrosa"})
        segunda.refresh_from_db()
        self.assertEqual(segunda.status, Activity.Status.IN_PROGRESS)
        self.assertTrue(Notice.objects.filter(recipient=self.ana.user, text="Foto borrosa").exists())
        self.login("ana")
        self.client.post(reverse("evidence_create", args=[segunda.pk]), {"file": png_file()})
        self.login("coord")
        self.client.post(reverse("evidence_validate", args=[segunda.evidences.latest("pk").pk]), {"code": segunda.code})
        self.client.post(reverse("tube_close", args=[entry.pk]))
        entry.refresh_from_db()
        self.t1.refresh_from_db()
        self.assertEqual((entry.status, self.t1.status), ("done", "Completada"))

    def test_puntos_en_periodo_de_aprobacion_aunque_se_reasigne(self):
        from unittest.mock import patch
        from operaciones.calculos import logrado_por_item
        from sgr_core.models import ProjectItem
        anterior = Period.objects.create(name="Anterior", start_date=date(2026, 7, 1),
                                         end_date=date(2026, 9, 30), quarter=3, status="Cerrado")
        item = ProjectItem.objects.create(name="Informe", requires_contact=False)
        self.act.item, self.act.execution_date = item, anterior.end_date
        self.act.save()
        self.login("ana")
        self.client.post(reverse("evidence_create", args=[self.act.pk]), {"file": png_file()})
        ev = self.act.evidences.get()
        self.assertIn(self.act.code, ev.file.name)
        self.t1.assigned_to = self.coord
        self.t1.save(update_fields=["assigned_to"])
        self.login()
        with patch("portal.agenda_views.timezone.localdate", return_value=date(2026, 10, 1)):
            self.client.post(reverse("evidence_validate", args=[ev.pk]), {"code": self.act.code})
        self.assertEqual(logrado_por_item(self.ana, anterior), {})
        self.assertEqual(logrado_por_item(self.ana, self.t1.goal.period), {item.pk: 1})

    def test_flujo_de_tres_actividades_con_cierre_entre_aprobaciones(self):
        from unittest.mock import patch
        from operaciones.models import PeriodTransfer
        from sgr_core.models import Position, PositionItemGoal, ProjectItem

        origen = self.t1.goal.period
        destino = Period.objects.create(name="Siguiente", start_date=date(2027, 1, 1),
                                        end_date=date(2027, 3, 31), quarter=1)
        cargo = Position.objects.create(code="CAR02", name="Gestión territorial")
        self.ana.position = cargo
        self.ana.save(update_fields=["position"])
        item = ProjectItem.objects.create(name="Informe territorial", requires_contact=False)
        for periodo in (origen, destino):
            PositionItemGoal.objects.create(period=periodo, position=cargo, item=item,
                                           weight=100, target_value=4)
        delegado = make_employee("delegada", "10.000.004-4", self.d1, self.roles["ROL03"])
        tarea = Task.objects.create(goal=self.t1.goal, title="Recorrido intertrimestral",
                                    assigned_to=self.ana, due_date=origen.end_date)
        self.t1.status = self.t2.status = "Completada"
        for existente in (self.t1, self.t2):
            existente.save(update_fields=["status"])

        def enviar(ruta, pk, datos=None):
            return self.client.post(reverse(ruta, args=[pk]), datos or {})

        def revisar(act, decision):
            return enviar("evidence_validate", act.evidences.latest("pk").pk, {
                "decision": decision, "code": act.code, "notes": "Repetir foto en terreno",
            })

        def seleccionar(periodo, ruta):
            path = reverse(ruta)
            response = self.client.post(reverse("switch_period"), {
                "period": periodo.pk, "next": path,
            }, follow=True)
            self.assertRedirects(response, path)
            self.assertEqual(response.context["sgr_active_period"], periodo)
            return response

        def comprobar_resultados(periodo, logradas, pendientes):
            self.assertEqual(seleccionar(periodo, "home").context["kpis"]["pendientes"], pendientes)
            filas = seleccionar(periodo, "reports").context["reporte_funcionarios"]
            resultado = next(f["cumplimiento"] for f in filas if f["employee"] == self.ana)
            self.assertEqual(resultado["items"][0]["logrado"], logradas)
            self.assertEqual(resultado["puntaje_total"], 25 * logradas)

        with patch("django.utils.timezone.localdate", return_value=date(2026, 12, 29)):
            self.login("ana")
            for nombre in ("Visita", "Informe", "Entrega"):
                enviar("activity_create", tarea.pk, {"name": nombre, "item": item.pk,
                                                     "execution_date": "2026-12-29"})
            actividades = list(tarea.activities.order_by("pk"))
            self.assertEqual(len(actividades), 3)
            entrada = TubeEntry.objects.get(source_task=tarea)
            for act in actividades:
                enviar("evidence_create", act.pk, {"file": png_file()})
            self.login("coord")
            for act in actividades[:2]:
                revisar(act, "approved")
            revisar(actividades[2], "rejected")
            self.assertContains(self.client.get(reverse("tube_detail", args=[entrada.pk])), "2 de 3 aprobadas")
            enviar("tube_close", entrada.pk)
            comprobar_resultados(origen, 2, 1)
            self.login("superadmin")
            self.client.post(reverse("period_close"), {"periodo": origen.pk, "confirmar": "1"})
            self.assertEqual(PeriodTransfer.objects.filter(origin=origen, destination=destino, tube=entrada).count(), 1)
            entrada.refresh_from_db()
            self.assertEqual((entrada.carried_to_period, entrada.status, entrada.priority,
                              entrada.responsible, entrada.due_date),
                             (destino, "pending", True, self.ana, tarea.due_date))
            for ruta in ("tasks", "tubes"):
                self.assertContains(seleccionar(origen, ruta), "Traspasado a")
                self.assertContains(seleccionar(destino, ruta), tarea.title)
            comprobar_resultados(origen, 2, 0)
            comprobar_resultados(destino, 0, 1)

        with patch("django.utils.timezone.localdate", return_value=date(2027, 1, 4)):
            self.login(delegado.user.username)
            self.assertContains(self.client.get(reverse("tube_detail", args=[entrada.pk])), tarea.title)
            self.assertEqual(revisar(actividades[2], "approved").status_code, 403)
            self.login("luis")
            self.assertEqual(self.client.get(reverse("tube_detail", args=[entrada.pk])).status_code, 404)
            self.login("ana")
            self.assertContains(self.client.get(reverse("notices")), "Repetir foto en terreno")
            enviar("evidence_create", actividades[2].pk, {"file": png_file()})
            self.login("coord")
            revisar(actividades[2], "approved")
            comprobar_resultados(destino, 1, 1)
            for _ in range(2):
                enviar("tube_close", entrada.pk)
            comprobar_resultados(origen, 2, 0)
            comprobar_resultados(destino, 1, 0)
            entrada.refresh_from_db()
            tarea.refresh_from_db()
            self.assertEqual((entrada.status, tarea.status), ("done", "Completada"))
