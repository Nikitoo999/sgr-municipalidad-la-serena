"""Tubo de compromisos completo: asignación, estados y vencimientos, cierre,
evidencias, validación de evidencias e historial de cambios."""

import io
import shutil
import tempfile
from datetime import timedelta
from types import SimpleNamespace

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from operaciones import tube_rules
from operaciones.models import Notice, TubeEntry, TubeEvidence, TubeStatusChange
from portal.tests.helpers import (
    DEMO_PASSWORD, TEST_STORAGES, ensure_roles, make_delegation, make_employee, make_user,
)

MEDIA_TMP = tempfile.mkdtemp(prefix="sgr_media_tubo_compromisos_")


def png_file(name="avance.png"):
    buffer = io.BytesIO()
    Image.new("RGB", (12, 12), "white").save(buffer, format="PNG")
    return SimpleUploadedFile(name, buffer.getvalue(), content_type="image/png")


def pdf_file(name="acta.pdf", content=b"%PDF-1.4\n% acta de entrega\n%%EOF\n"):
    return SimpleUploadedFile(name, content, content_type="application/pdf")


@override_settings(STORAGES=TEST_STORAGES, MEDIA_ROOT=MEDIA_TMP)
class TuboCompromisosBase(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.addClassCleanup(shutil.rmtree, MEDIA_TMP, ignore_errors=True)

    @classmethod
    def setUpTestData(cls):
        roles = ensure_roles()
        cls.d1 = make_delegation("Centro", "DEL01", color="#C62828")
        cls.d2 = make_delegation("Avenida del Mar", "DEL02", color="#1565C0")
        make_user("superadmin", is_superuser=True, is_staff=True)
        cls.dele = make_employee("dele", "10.000.010-1", cls.d1, roles["ROL03"], first_name="Dora", last_name="Delegada")
        cls.coord = make_employee("coord", "10.000.011-K", cls.d1, roles["ROL02"], first_name="Carla", last_name="Coord")
        cls.coord.authorized_delegations.set([cls.d1])
        cls.ana = make_employee("ana", "10.000.001-1", cls.d1, roles["ROL04"], first_name="Ana", last_name="Pérez")
        cls.luis = make_employee("luis", "10.000.002-2", cls.d1, roles["ROL04"], first_name="Luis", last_name="Rojas")
        cls.pedro = make_employee("pedro", "10.000.003-3", cls.d2, roles["ROL04"], first_name="Pedro", last_name="Soto")
        cls.hoy = timezone.localdate()
        cls.t1 = TubeEntry.objects.create(
            delegation=cls.d1, title="Poda en plaza", requester="JJVV Centro", contact_phone="+56911111111",
            responsible=cls.ana, request_date=cls.hoy, due_date=cls.hoy + timedelta(days=2),
        )
        cls.t2 = TubeEntry.objects.create(
            delegation=cls.d1, title="Bache sin dueño", requester="Vecino", request_date=cls.hoy,
        )

    def login(self, username):
        self.assertTrue(self.client.login(username=username, password=DEMO_PASSWORD))

    def post(self, name, pk, data=None, **extra):
        return self.client.post(reverse(name, args=[pk]), data or {}, **extra)

    def evidencia(self, entrada=None, uploaded_by=None, status="pending", sequence=None):
        entrada = entrada or self.t1
        if sequence is None:
            sequence = TubeEvidence.objects.filter(entry=entrada).count() + 1
        return TubeEvidence.objects.create(
            entry=entrada, sequence=sequence, file=png_file(), description="Avance de la poda",
            uploaded_by=uploaded_by or self.ana.user, review_status=status,
        )

    def cerrar_no_aplica(self, entrada):
        entrada.status = TubeEntry.Status.NOT_APPLICABLE
        entrada.closure_notes = "Duplicada"
        entrada.save()
        return entrada


class AsignacionTests(TuboCompromisosBase):
    def test_primera_asignacion_sin_motivo_avisa_al_responsable(self):
        self.login("dele")
        self.post("tube_reassign", self.t2.pk, {"responsible": self.ana.pk})
        self.t2.refresh_from_db()
        self.assertEqual(self.t2.responsible, self.ana)
        cambio = self.t2.history.get(kind=TubeStatusChange.Kind.ASSIGN)
        self.assertEqual((cambio.from_value, cambio.to_value), ("Sin asignar", "Ana Pérez"))
        aviso = Notice.objects.get(recipient=self.ana.user)
        self.assertIn(self.t2.code, aviso.title)
        self.assertEqual(aviso.url, reverse("tube_detail", args=[self.t2.pk]))

    def test_reasignacion_exige_motivo_y_avisa_a_ambos(self):
        self.login("dele")
        self.post("tube_reassign", self.t1.pk, {"responsible": self.luis.pk})
        self.t1.refresh_from_db()
        self.assertEqual(self.t1.responsible, self.ana)
        self.post("tube_reassign", self.t1.pk, {"responsible": self.luis.pk, "notes": "Ana con licencia"})
        self.t1.refresh_from_db()
        self.assertEqual(self.t1.responsible, self.luis)
        cambio = self.t1.history.get(kind=TubeStatusChange.Kind.REASSIGN)
        self.assertEqual(cambio.notes, "Ana con licencia")
        self.assertTrue(Notice.objects.filter(recipient=self.luis.user).exists())
        self.assertTrue(Notice.objects.filter(recipient=self.ana.user, title__contains="Luis Rojas").exists())

    def test_responsable_de_otra_delegacion_no_se_asigna(self):
        self.login("dele")
        self.post("tube_reassign", self.t2.pk, {"responsible": self.pedro.pk})
        self.t2.refresh_from_db()
        self.assertIsNone(self.t2.responsible)

    def test_funcionario_no_puede_asignar(self):
        self.login("ana")
        resp = self.post("tube_reassign", self.t1.pk, {"responsible": self.luis.pk, "notes": "Me voy de vacaciones"})
        self.assertEqual(resp.status_code, 403)

    def test_ingreso_con_responsable_registra_asignacion_y_aviso(self):
        self.login("superadmin")
        self.client.post(reverse("tube_create"), {
            "delegation": self.d1.pk, "channel": "delegation", "title": "Retiro de escombros",
            "origin": "EXT", "requester": "Vecina", "request_date": self.hoy.isoformat(),
            "responsible": self.luis.pk,
        })
        nueva = TubeEntry.objects.get(title="Retiro de escombros")
        self.assertEqual(
            list(nueva.history.values_list("kind", flat=True)),
            [TubeStatusChange.Kind.CREATED, TubeStatusChange.Kind.ASSIGN],
        )
        self.assertTrue(Notice.objects.filter(recipient=self.luis.user, title__contains=nueva.code).exists())

    def test_filtros_por_responsable(self):
        propia = TubeEntry.objects.create(
            delegation=self.d1, title="Compromiso de la delegada", requester="X",
            responsible=self.dele, request_date=self.hoy,
        )
        self.login("superadmin")
        resp = self.client.get(reverse("tubes"), {"resp": "sin", "vista": "planilla"})
        self.assertContains(resp, "Bache sin dueño")
        self.assertNotContains(resp, "Poda en plaza")
        resp = self.client.get(reverse("tubes"), {"resp": str(self.ana.pk), "vista": "planilla"})
        self.assertContains(resp, "Poda en plaza")
        self.assertNotContains(resp, "Bache sin dueño")
        self.login("dele")
        resp = self.client.get(reverse("tubes"), {"resp": "mios"})
        self.assertContains(resp, propia.title)
        self.assertNotContains(resp, "Poda en plaza")
        self.assertContains(resp, 'name="resp"')

    def test_funcionario_no_ve_filtro_de_responsable(self):
        self.login("ana")
        resp = self.client.get(reverse("tubes"))
        self.assertNotContains(resp, 'name="resp"')


class EstadosYVencimientosTests(TuboCompromisosBase):
    def test_no_aplica_exige_motivo(self):
        self.login("dele")
        self.post("tube_status", self.t2.pk, {"status": "not_applicable"})
        self.t2.refresh_from_db()
        self.assertEqual(self.t2.status, TubeEntry.Status.RECEIVED)
        self.post("tube_status", self.t2.pk, {"status": "not_applicable", "notes": "Corresponde a Vialidad"})
        self.t2.refresh_from_db()
        self.assertEqual(self.t2.status, TubeEntry.Status.NOT_APPLICABLE)
        self.assertEqual(self.t2.closure_notes, "Corresponde a Vialidad")
        cambio = self.t2.history.get(kind=TubeStatusChange.Kind.DISCARDED)
        self.assertEqual((cambio.from_value, cambio.to_value), ("Ingresado", "No aplica"))

    def test_cerrada_no_cambia_de_estado_sin_reabrir(self):
        self.cerrar_no_aplica(self.t2)
        self.login("dele")
        resp = self.post("tube_status", self.t2.pk, {"status": "pending"}, HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertEqual(resp.status_code, 400)
        self.assertIn("reábrela", resp.json()["message"])
        self.t2.refresh_from_db()
        self.assertEqual(self.t2.status, TubeEntry.Status.NOT_APPLICABLE)

    def test_reabrir_exige_motivo_y_vuelve_a_pendiente(self):
        self.cerrar_no_aplica(self.t1)
        self.login("dele")
        self.post("tube_reopen", self.t1.pk, {"notes": ""})
        self.t1.refresh_from_db()
        self.assertEqual(self.t1.status, TubeEntry.Status.NOT_APPLICABLE)
        self.post("tube_reopen", self.t1.pk, {"notes": "Sí corresponde a la delegación"})
        self.t1.refresh_from_db()
        self.assertEqual(self.t1.status, TubeEntry.Status.PENDING)
        self.assertEqual(self.t1.closure_notes, "")
        cambio = self.t1.history.get(kind=TubeStatusChange.Kind.REOPENED)
        self.assertEqual((cambio.from_value, cambio.to_value), ("No aplica", "Pendiente"))
        self.assertTrue(Notice.objects.filter(recipient=self.ana.user, title__contains="reabierta").exists())

    def test_reabrir_realizada_vuelve_a_en_proceso(self):
        self.login("superadmin")
        self.post("tube_close", self.t1.pk, {"proof_image": png_file(), "code": self.t1.verification_code})
        self.t1.refresh_from_db()
        self.assertEqual(self.t1.status, TubeEntry.Status.DONE)
        self.post("tube_reopen", self.t1.pk, {"notes": "Faltó podar el segundo árbol"})
        self.t1.refresh_from_db()
        self.assertEqual(self.t1.status, TubeEntry.Status.IN_PROGRESS)
        self.assertIsNone(self.t1.completed_at)

    def test_funcionario_no_puede_reabrir(self):
        self.cerrar_no_aplica(self.t1)
        self.login("ana")
        resp = self.post("tube_reopen", self.t1.pk, {"notes": "Quiero reabrirla"})
        self.assertEqual(resp.status_code, 403)

    def test_reprogramar_no_acepta_fecha_pasada_ni_la_misma(self):
        self.login("dele")
        ayer = self.hoy - timedelta(days=1)
        self.post("tube_reschedule", self.t1.pk, {"due_date": ayer.isoformat(), "notes": "Se atrasó el camión"})
        self.post("tube_reschedule", self.t1.pk, {"due_date": self.t1.due_date.isoformat(), "notes": "Misma fecha"})
        self.t1.refresh_from_db()
        self.assertEqual(self.t1.due_date, self.hoy + timedelta(days=2))
        self.assertFalse(self.t1.history.filter(kind=TubeStatusChange.Kind.RESCHEDULE).exists())

    def test_reprogramar_avisa_al_responsable(self):
        self.login("dele")
        nueva = self.hoy + timedelta(days=9)
        self.post("tube_reschedule", self.t1.pk, {"due_date": nueva.isoformat(), "notes": "Falta material"})
        self.assertTrue(Notice.objects.filter(recipient=self.ana.user, title__contains=f"{nueva:%d-%m-%Y}").exists())

    def test_contadores_y_filtro_de_vencimientos(self):
        TubeEntry.objects.create(
            delegation=self.d1, title="Luminaria atrasada", requester="X", responsible=self.ana,
            request_date=self.hoy - timedelta(days=20), due_date=self.hoy - timedelta(days=3),
        )
        TubeEntry.objects.create(
            delegation=self.d1, title="Realizada atrasada", requester="X", status="done",
            request_date=self.hoy - timedelta(days=20), due_date=self.hoy - timedelta(days=3),
        )
        self.login("superadmin")
        resp = self.client.get(reverse("tubes"))
        self.assertEqual(resp.context["plazos"], {"vencidos": 1, "proximos": 1, "sin_fecha": 1})
        self.assertContains(resp, "1 vencido")
        resp = self.client.get(reverse("tubes"), {"plazo": "vencidos", "vista": "planilla"})
        self.assertContains(resp, "Luminaria atrasada")
        self.assertNotContains(resp, "Poda en plaza")
        self.assertNotContains(resp, "Realizada atrasada")
        resp = self.client.get(reverse("tubes"), {"plazo": "sin_fecha", "vista": "planilla"})
        self.assertContains(resp, "Bache sin dueño")
        self.assertNotContains(resp, "Luminaria atrasada")


class CierreTests(TuboCompromisosBase):
    def test_cierre_guarda_resultado_en_la_ficha_y_el_historial(self):
        self.login("superadmin")
        self.post("tube_close", self.t1.pk, {
            "proof_image": png_file(), "code": self.t1.verification_code,
            "notes": "Se podaron los tres árboles",
        })
        self.t1.refresh_from_db()
        self.assertEqual(self.t1.status, TubeEntry.Status.DONE)
        self.assertEqual(self.t1.closure_notes, "Se podaron los tres árboles")
        self.assertIn("Se podaron los tres árboles", self.t1.history.get(kind=TubeStatusChange.Kind.CLOSED).notes)
        resp = self.client.get(reverse("tube_detail", args=[self.t1.pk]))
        self.assertContains(resp, "Resultado del cierre")

    def test_no_se_cierra_con_evidencias_pendientes(self):
        self.evidencia()
        self.login("superadmin")
        self.post("tube_close", self.t1.pk, {"proof_image": png_file(), "code": self.t1.verification_code})
        self.t1.refresh_from_db()
        self.assertEqual(self.t1.status, TubeEntry.Status.RECEIVED)

    def test_con_evidencias_revisadas_si_se_cierra(self):
        self.evidencia(status="approved")
        self.evidencia(status="rejected")
        self.login("superadmin")
        self.post("tube_close", self.t1.pk, {"proof_image": png_file(), "code": self.t1.verification_code})
        self.t1.refresh_from_db()
        self.assertEqual(self.t1.status, TubeEntry.Status.DONE)

    def test_no_aplica_no_se_cierra_como_realizada_sin_reabrir(self):
        self.cerrar_no_aplica(self.t1)
        self.login("superadmin")
        self.post("tube_close", self.t1.pk, {"proof_image": png_file(), "code": self.t1.verification_code})
        self.t1.refresh_from_db()
        self.assertEqual(self.t1.status, TubeEntry.Status.NOT_APPLICABLE)


class EvidenciasTests(TuboCompromisosBase):
    def test_responsable_adjunta_evidencia_con_codigo_en_el_nombre(self):
        self.login("ana")
        self.post("tube_evidence_create", self.t1.pk, {"file": png_file("poda.png"), "description": "Poda terminada"})
        evidencia = TubeEvidence.objects.get(entry=self.t1)
        self.assertEqual((evidencia.sequence, evidencia.review_status), (1, "pending"))
        self.assertEqual(evidencia.uploaded_by, self.ana.user)
        self.assertTrue(evidencia.file.name.startswith("tubos/evidencias/"))
        self.assertIn(f"{self.t1.code}_poda", evidencia.file.name)
        cambio = self.t1.history.get(kind=TubeStatusChange.Kind.EVIDENCE)
        self.assertEqual(cambio.to_value, "Evidencia 1 adjuntada")

    def test_pdf_valido_y_archivos_no_permitidos(self):
        self.login("ana")
        self.post("tube_evidence_create", self.t1.pk, {"file": pdf_file(), "description": "Acta de entrega"})
        self.post("tube_evidence_create", self.t1.pk, {
            "file": pdf_file("falso.pdf", b"no soy un pdf"), "description": "PDF falso",
        })
        self.post("tube_evidence_create", self.t1.pk, {
            "file": SimpleUploadedFile("script.exe", b"MZ..."), "description": "Ejecutable",
        })
        self.post("tube_evidence_create", self.t1.pk, {
            "file": SimpleUploadedFile("foto.png", b"texto"), "description": "Imagen falsa",
        })
        self.post("tube_evidence_create", self.t1.pk, {"file": png_file(), "description": "x"})
        self.assertEqual(
            list(TubeEvidence.objects.filter(entry=self.t1).values_list("description", flat=True)),
            ["Acta de entrega"],
        )

    def test_quien_edita_el_tubo_tambien_adjunta(self):
        self.login("dele")
        self.post("tube_evidence_create", self.t2.pk, {"file": png_file(), "description": "Foto del bache"})
        self.assertEqual(TubeEvidence.objects.filter(entry=self.t2).count(), 1)

    def test_funcionario_no_responsable_no_adjunta(self):
        self.login("luis")
        resp = self.post("tube_evidence_create", self.t1.pk, {"file": png_file(), "description": "No es mío"})
        self.assertEqual(resp.status_code, 404)
        self.assertFalse(TubeEvidence.objects.exists())

    def test_coordinador_sin_edicion_no_adjunta(self):
        self.login("coord")
        resp = self.post("tube_evidence_create", self.t1.pk, {"file": png_file(), "description": "Foto"})
        self.assertEqual(resp.status_code, 403)

    def test_no_se_adjunta_en_compromiso_cerrado(self):
        self.cerrar_no_aplica(self.t1)
        self.login("ana")
        self.post("tube_evidence_create", self.t1.pk, {"file": png_file(), "description": "Foto tardía"})
        self.assertFalse(TubeEvidence.objects.exists())

    def test_tope_de_evidencias_vigentes(self):
        for _ in range(tube_rules.MAX_EVIDENCES):
            self.evidencia()
        self.evidencia(status="rejected")
        self.login("ana")
        self.post("tube_evidence_create", self.t1.pk, {"file": png_file(), "description": "Una más"})
        self.assertEqual(TubeEvidence.objects.filter(entry=self.t1).count(), tube_rules.MAX_EVIDENCES + 1)

    def test_quitar_evidencia_pendiente_pero_no_la_revisada(self):
        pendiente = self.evidencia()
        aprobada = self.evidencia(status="approved")
        self.login("ana")
        self.client.post(reverse("tube_evidence_delete", args=[pendiente.pk]))
        self.client.post(reverse("tube_evidence_delete", args=[aprobada.pk]))
        pendiente.refresh_from_db()
        aprobada.refresh_from_db()
        self.assertIsNotNone(pendiente.deleted_at)
        self.assertIsNone(aprobada.deleted_at)
        cambio = self.t1.history.get(kind=TubeStatusChange.Kind.EVIDENCE)
        self.assertEqual((cambio.from_value, cambio.to_value), ("Evidencia 1", "Quitada"))
        # El correlativo no se reutiliza después de quitar una evidencia.
        self.client.post(reverse("tube_evidence_create", args=[self.t1.pk]),
                         {"file": png_file(), "description": "Foto corregida"})
        self.assertEqual(TubeEvidence.alive.filter(entry=self.t1).order_by("-sequence").first().sequence, 3)

    def test_tablero_y_detalle_muestran_las_evidencias(self):
        self.evidencia()
        self.login("superadmin")
        resp = self.client.get(reverse("tubes"))
        self.assertContains(resp, "Evidencias: 1 · 1 por validar")
        resp = self.client.get(reverse("tube_detail", args=[self.t1.pk]))
        self.assertContains(resp, "Avance de la poda")
        self.assertContains(resp, "1 evidencia por validar")
        # Miniatura en la tabla (la imagen se ve reducida, no completa).
        self.assertContains(resp, 'class="td-thumb"')
        self.assertContains(resp, "Vista previa de la evidencia 1")
        # Vista previa del archivo elegido y botón para quitarlo antes de subir.
        self.assertContains(resp, 'id="ev-prev"')
        self.assertContains(resp, "Quitar archivo")


class ValidacionTests(TuboCompromisosBase):
    def setUp(self):
        self.ev = self.evidencia()

    def revisar(self, decision, notes=""):
        return self.client.post(reverse("tube_evidence_review", args=[self.ev.pk]),
                                {"decision": decision, "notes": notes})

    def test_delegado_aprueba_la_evidencia_del_funcionario(self):
        self.login("dele")
        self.revisar("approved")
        self.ev.refresh_from_db()
        self.assertEqual(self.ev.review_status, "approved")
        self.assertEqual(self.ev.reviewed_by, self.dele.user)
        self.assertIsNotNone(self.ev.reviewed_at)
        cambio = self.t1.history.get(kind=TubeStatusChange.Kind.REVIEW)
        self.assertEqual((cambio.from_value, cambio.to_value), ("Evidencia 1: pendiente", "Aprobada"))

    def test_rechazar_o_pedir_correccion_exige_observacion_y_avisa(self):
        self.login("dele")
        self.revisar("rejected")
        self.ev.refresh_from_db()
        self.assertEqual(self.ev.review_status, "pending")
        self.revisar("correction", "La foto no muestra la poda")
        self.ev.refresh_from_db()
        self.assertEqual(self.ev.review_status, "correction")
        self.assertEqual(self.ev.review_notes, "La foto no muestra la poda")
        aviso = Notice.objects.get(recipient=self.ana.user)
        self.assertIn("corrección solicitada", aviso.title)
        self.assertEqual(aviso.text, "La foto no muestra la poda")

    def test_segregacion_de_funciones(self):
        propia = TubeEntry.objects.create(
            delegation=self.d1, title="Compromiso de la delegada", requester="X",
            responsible=self.dele, request_date=self.hoy,
        )
        subida_por_delegada = self.evidencia(entrada=self.t2, uploaded_by=self.dele.user)
        de_su_compromiso = self.evidencia(entrada=propia, uploaded_by=make_user("otro"))
        self.login("dele")
        for evidencia in (subida_por_delegada, de_su_compromiso):
            self.client.post(reverse("tube_evidence_review", args=[evidencia.pk]), {"decision": "approved"})
            evidencia.refresh_from_db()
            self.assertEqual(evidencia.review_status, "pending")
        # La coordinadora (otro verificador) sí puede validarlas.
        self.login("coord")
        self.client.post(reverse("tube_evidence_review", args=[subida_por_delegada.pk]), {"decision": "approved"})
        subida_por_delegada.refresh_from_db()
        self.assertEqual(subida_por_delegada.review_status, "approved")

    def test_funcionario_no_valida(self):
        self.login("luis")
        self.assertEqual(self.revisar("approved").status_code, 403)

    def test_la_validacion_no_se_repite(self):
        self.login("dele")
        self.revisar("approved")
        self.revisar("rejected", "Me arrepentí de aprobar")
        self.ev.refresh_from_db()
        self.assertEqual(self.ev.review_status, "approved")
        self.assertEqual(self.t1.history.filter(kind=TubeStatusChange.Kind.REVIEW).count(), 1)

    def test_alerta_para_el_verificador_y_para_quien_subio(self):
        self.login("dele")
        resp = self.client.get(reverse("notices"))
        self.assertIn("Evidencia del tubo por validar", [a.tipo for a in resp.context["pendientes"]])
        self.revisar("rejected", "Foto borrosa")
        self.login("ana")
        resp = self.client.get(reverse("notices"))
        tipos = [a.tipo for a in resp.context["pendientes"]]
        self.assertIn("Evidencia observada", tipos)
        self.assertNotIn("Evidencia del tubo por validar", tipos)

    def test_formulario_de_validacion_solo_para_quien_puede(self):
        self.login("dele")
        resp = self.client.get(reverse("tube_detail", args=[self.t1.pk]))
        self.assertContains(resp, reverse("tube_evidence_review", args=[self.ev.pk]))
        self.login("ana")
        resp = self.client.get(reverse("tube_detail", args=[self.t1.pk]))
        self.assertNotContains(resp, reverse("tube_evidence_review", args=[self.ev.pk]))


class HistorialYEdicionTests(TuboCompromisosBase):
    def datos(self, **extra):
        datos = {
            "title": self.t1.title, "channel": self.t1.channel, "origin": self.t1.origin,
            "requester": self.t1.requester, "contact_phone": self.t1.contact_phone,
            "territory": "", "support_area": "", "letter_number": "", "organization": "", "notes": "",
        }
        datos.update(extra)
        return datos

    def test_editar_datos_registra_cada_campo(self):
        self.login("dele")
        self.post("tube_edit", self.t1.pk, self.datos(contact_phone="+56922222222", territory="Las Compañías"))
        self.t1.refresh_from_db()
        self.assertEqual((self.t1.contact_phone, self.t1.territory), ("+56922222222", "Las Compañías"))
        cambio = self.t1.history.get(kind=TubeStatusChange.Kind.EDITED)
        self.assertEqual(cambio.to_value, "Teléfono de contacto, Territorio")
        self.assertIn("«+56911111111» → «+56922222222»", cambio.notes)
        self.assertIn("Territorio: «—» → «Las Compañías»", cambio.notes)

    def test_en_la_ventana_emergente_la_ficha_sigue_abierta(self):
        """Desde el modal, cada acción vuelve a la misma ficha para hacer varias seguidas."""
        self.login("dele")
        detalle = reverse("tube_detail", args=[self.t1.pk])
        resp = self.client.get(detalle + "?modal=1")
        self.assertContains(resp, f'name="next" value="{detalle}?modal=1"')
        self.assertContains(resp, f'action="{reverse("tube_update", args=[self.t1.pk])}"')
        resp = self.post("tube_update", self.t1.pk, {
            **self.datos(territory="Centro"), "status": self.t1.status,
            "due_date": self.t1.due_date.isoformat(), "responsible": self.ana.pk,
            "next": detalle + "?modal=1",
        })
        self.assertRedirects(resp, detalle + "?modal=1", fetch_redirect_response=False)
        resp = self.client.get(detalle + "?modal=1")
        self.assertEqual(resp["X-Frame-Options"], "SAMEORIGIN")
        self.assertContains(resp, "1 cambio guardado (territorio)")

    def test_editar_sin_cambios_no_registra(self):
        self.login("dele")
        self.post("tube_edit", self.t1.pk, self.datos())
        self.assertFalse(self.t1.history.filter(kind=TubeStatusChange.Kind.EDITED).exists())

    def test_no_se_editan_datos_de_un_compromiso_cerrado(self):
        self.cerrar_no_aplica(self.t1)
        self.login("dele")
        self.post("tube_edit", self.t1.pk, self.datos(title="Otro título"))
        self.t1.refresh_from_db()
        self.assertEqual(self.t1.title, "Poda en plaza")

    def test_funcionario_no_edita(self):
        self.login("ana")
        self.assertEqual(self.post("tube_edit", self.t1.pk, self.datos(title="Otro")).status_code, 403)

    def test_ficha_muestra_acciones_segun_el_rol(self):
        self.login("dele")
        resp = self.client.get(reverse("tube_detail", args=[self.t2.pk]))
        for texto in ("Adjuntar evidencia", "Actualizar compromiso", "Guardar cambios",
                      "Cerrar como «No aplica»", "Datos del compromiso (título", "Historial de cambios"):
            self.assertContains(resp, texto)
        self.assertContains(resp, 'action="/cumplimiento/tubos/%d/actualizar/"' % self.t2.pk, count=1)
        for vieja in ("tube_reschedule", "tube_reassign", "tube_edit"):
            self.assertNotContains(resp, reverse(vieja, args=[self.t2.pk]))
        self.login("ana")
        resp = self.client.get(reverse("tube_detail", args=[self.t1.pk]))
        self.assertContains(resp, "Adjuntar evidencia")
        self.assertNotContains(resp, reverse("tube_update", args=[self.t1.pk]))
        self.assertNotContains(resp, "Datos del compromiso (título")
        self.assertNotContains(resp, "Cerrar como «No aplica»")

    def test_historial_completo_de_un_compromiso(self):
        self.login("dele")
        self.post("tube_reassign", self.t2.pk, {"responsible": self.ana.pk})
        self.post("tube_status", self.t2.pk, {"status": "in_progress", "notes": "Cuadrilla en terreno"})
        self.post("tube_reschedule", self.t2.pk, {
            "due_date": (self.hoy + timedelta(days=5)).isoformat(), "notes": "Lluvia",
        })
        self.login("ana")
        self.post("tube_evidence_create", self.t2.pk, {"file": png_file(), "description": "Bache tapado"})
        self.login("dele")
        evidencia = TubeEvidence.objects.get(entry=self.t2)
        self.client.post(reverse("tube_evidence_review", args=[evidencia.pk]), {"decision": "approved"})
        self.post("tube_close", self.t2.pk, {"proof_image": png_file(), "code": self.t2.verification_code})
        self.post("tube_reopen", self.t2.pk, {"notes": "Se volvió a abrir el bache"})
        self.assertEqual(
            list(self.t2.history.values_list("kind", flat=True)),
            ["assign", "status", "reschedule", "evidence", "review", "closed", "reopened"],
        )
        resp = self.client.get(reverse("tube_detail", args=[self.t2.pk]))
        for etiqueta in ("Asignación", "Cambio de estado", "Reprogramación", "Evidencia",
                         "Validación de evidencia", "Cierre con foto y código", "Reapertura"):
            self.assertContains(resp, etiqueta)


@override_settings(STORAGES=TEST_STORAGES)
class ActualizacionConjuntaTests(TuboCompromisosBase):
    """Formulario único: estado, fecha, responsable y datos con un solo botón."""

    def form(self, entrada, **extra):
        datos = {
            "status": entrada.status,
            "due_date": entrada.due_date.isoformat() if entrada.due_date else "",
            "responsible": entrada.responsible_id or "",
            "reason": "",
            "title": entrada.title, "channel": entrada.channel, "origin": entrada.origin,
            "requester": entrada.requester, "contact_phone": entrada.contact_phone,
            "territory": entrada.territory, "support_area": entrada.support_area,
            "letter_number": entrada.letter_number, "organization": entrada.organization_id or "",
            "notes": entrada.notes,
        }
        datos.update(extra)
        return datos

    def mensajes(self, resp):
        return [str(m) for m in resp.context["messages"]]

    def test_varios_cambios_quedan_en_un_solo_registro(self):
        self.login("dele")
        nueva = self.hoy + timedelta(days=6)
        resp = self.post("tube_update", self.t1.pk, self.form(
            self.t1, status="in_progress", due_date=nueva.isoformat(), responsible=self.luis.pk,
            territory="Las Compañías", reason="Ana con licencia",
        ), follow=True)
        self.t1.refresh_from_db()
        self.assertEqual(
            (self.t1.status, self.t1.due_date, self.t1.responsible_id, self.t1.territory),
            ("in_progress", nueva, self.luis.pk, "Las Compañías"),
        )
        cambio = self.t1.history.get()
        self.assertEqual(cambio.kind, TubeStatusChange.Kind.UPDATED)
        self.assertEqual(cambio.to_value, "Estado, Fecha de compromiso, Responsable, Territorio")
        for texto in ("«Ana Pérez» → «Luis Rojas»", f"→ «{nueva:%d-%m-%Y}»", "Motivo: Ana con licencia"):
            self.assertIn(texto, cambio.notes)
        self.assertIn("4 cambios guardados", self.mensajes(resp)[0])
        self.assertTrue(Notice.objects.filter(recipient=self.luis.user, title__contains="Te asignaron").exists())
        self.assertTrue(Notice.objects.filter(recipient=self.ana.user, title__contains="Luis Rojas").exists())
        detalle = self.client.get(reverse("tube_detail", args=[self.t1.pk]))
        self.assertContains(detalle, "Actualización (varios cambios)")
        self.assertContains(detalle, "reprogramada 1 vez")

    def test_un_solo_cambio_usa_su_propio_tipo(self):
        self.login("dele")
        self.post("tube_update", self.t1.pk, self.form(self.t1, status="pending"))
        cambio = self.t1.history.get()
        self.assertEqual((cambio.kind, cambio.to_value), (TubeStatusChange.Kind.STATUS, "Pendiente"))

    def test_si_algo_falla_no_se_guarda_nada(self):
        self.login("dele")
        resp = self.post("tube_update", self.t1.pk, self.form(
            self.t1, status="in_progress", due_date=(self.hoy + timedelta(days=9)).isoformat(),
        ), follow=True)
        self.t1.refresh_from_db()
        self.assertEqual(self.t1.status, "received")
        self.assertEqual(self.t1.due_date, self.hoy + timedelta(days=2))
        self.assertFalse(self.t1.history.exists())
        self.assertIn("No se guardó ningún cambio", self.mensajes(resp)[0])
        self.assertIn("motivo de la reprogramación", self.mensajes(resp)[0])

    def test_sin_cambios_no_registra(self):
        self.login("dele")
        resp = self.post("tube_update", self.t1.pk, self.form(self.t1), follow=True)
        self.assertFalse(self.t1.history.exists())
        self.assertIn("no hubo cambios", self.mensajes(resp)[0])

    def test_primera_asignacion_y_fecha_sin_motivo_de_reasignacion(self):
        self.login("dele")
        nueva = self.hoy + timedelta(days=3)
        self.post("tube_update", self.t2.pk, self.form(
            self.t2, responsible=self.ana.pk, due_date=nueva.isoformat(), reason="Plazo acordado",
        ))
        self.t2.refresh_from_db()
        self.assertEqual((self.t2.responsible_id, self.t2.due_date), (self.ana.pk, nueva))
        self.assertEqual(self.t2.history.get().to_value, "Fecha de compromiso, Responsable")

    def test_no_se_quita_la_fecha_ni_se_cierra_desde_aqui(self):
        self.login("dele")
        self.post("tube_update", self.t1.pk, self.form(self.t1, due_date=""))
        self.post("tube_update", self.t1.pk, self.form(self.t1, status="not_applicable", reason="Duplicada"))
        self.post("tube_update", self.t1.pk, self.form(self.t1, status="done"))
        self.t1.refresh_from_db()
        self.assertEqual((self.t1.status, self.t1.due_date), ("received", self.hoy + timedelta(days=2)))
        self.assertFalse(self.t1.history.exists())

    def test_compromiso_cerrado_no_se_actualiza(self):
        self.cerrar_no_aplica(self.t1)
        self.login("dele")
        self.post("tube_update", self.t1.pk, self.form(self.t1, status="pending", title="Otro"))
        self.t1.refresh_from_db()
        self.assertEqual((self.t1.status, self.t1.title), ("not_applicable", "Poda en plaza"))

    def test_valor_antiguo_no_se_cambia_si_nadie_lo_toca(self):
        TubeEntry.objects.filter(pk=self.t1.pk).update(channel="office")
        self.t1.refresh_from_db()
        self.login("dele")
        resp = self.client.get(reverse("tube_detail", args=[self.t1.pk]))
        self.assertContains(resp, "Sin canal válido (office)")
        self.post("tube_update", self.t1.pk, self.form(self.t1, status="pending", contact_phone="+56933333333"))
        self.t1.refresh_from_db()
        self.assertEqual((self.t1.channel, self.t1.status, self.t1.contact_phone),
                         ("office", "pending", "+56933333333"))
        self.assertEqual(self.t1.history.get().to_value, "Estado, Teléfono de contacto")
        self.post("tube_update", self.t1.pk, self.form(self.t1, channel="letters"))
        self.t1.refresh_from_db()
        self.assertEqual(self.t1.channel, "letters")

    def test_funcionario_no_puede_actualizar(self):
        self.login("ana")
        resp = self.post("tube_update", self.t1.pk, self.form(self.t1, status="pending"))
        self.assertEqual(resp.status_code, 403)


class ReglasDelTuboTests(SimpleTestCase):
    """Reglas puras de ``operaciones.tube_rules`` (sin base de datos)."""

    def entrada(self, **extra):
        datos = {
            "status": "received", "code": "TUB-00001", "source_task_id": None, "responsible_id": None,
            "responsible": None, "request_date": timezone.localdate(), "due_date": None,
        }
        datos.update(extra)
        return SimpleNamespace(**datos)

    def test_estados(self):
        abierta = self.entrada()
        self.assertEqual(tube_rules.status_change_error(abierta, "pending"), "")
        self.assertIn("Realizado", tube_rules.status_change_error(abierta, "done"))
        self.assertIn("motivo", tube_rules.status_change_error(abierta, "not_applicable", "no"))
        self.assertEqual(tube_rules.status_change_error(abierta, "not_applicable", "Duplicada"), "")
        de_tarea = self.entrada(source_task_id=7)
        self.assertIn("aprobación final", tube_rules.status_change_error(de_tarea, "not_applicable", "Duplicada"))
        cerrada = self.entrada(status="not_applicable")
        self.assertIn("reábrela", tube_rules.status_change_error(cerrada, "pending"))

    def test_cierre_y_reapertura(self):
        abierta = self.entrada()
        self.assertEqual(tube_rules.closure_error(abierta), "")
        self.assertIn("2 evidencias pendientes", tube_rules.closure_error(abierta, 2))
        self.assertIn("sigue abierta", tube_rules.reopen_error(abierta, "Motivo largo"))
        realizada = self.entrada(status="done")
        self.assertIn("motivo", tube_rules.reopen_error(realizada, ""))
        self.assertEqual(tube_rules.reopen_error(realizada, "Trabajo incompleto"), "")
        self.assertEqual(tube_rules.REOPEN_TARGET["done"], "in_progress")

    def test_asignacion_y_reprogramacion(self):
        sin_responsable = self.entrada()
        funcionario = SimpleNamespace(pk=3)
        self.assertEqual(tube_rules.assignment_error(sin_responsable, funcionario, ""), "")
        con_responsable = self.entrada(responsible_id=2)
        self.assertIn("motivo", tube_rules.assignment_error(con_responsable, funcionario, ""))
        hoy = timezone.localdate()
        self.assertIn("anterior a hoy",
                      tube_rules.reschedule_error(self.entrada(request_date=hoy - timedelta(days=5)),
                                                  hoy - timedelta(days=1), "Motivo", today=hoy))
        self.assertEqual(tube_rules.reschedule_error(sin_responsable, hoy + timedelta(days=3), "Lluvia", today=hoy), "")
