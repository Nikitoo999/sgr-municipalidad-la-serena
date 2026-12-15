"""Pruebas del motor de cumplimiento (3.6): logrado, tope, meta 0 y semáforo."""
from datetime import date
from decimal import Decimal

from django.test import SimpleTestCase, TestCase

from operaciones.calculos import (
    calcular_cumplimiento, logrado_por_item, puntaje_item, razon_logro, registros_contados, semaforo,
)
from operaciones.models import Activity,EmployeeFeedback, EmployeeDayOff, Evidence, Task, TubeEntry
from portal.tests.helpers import ensure_roles, make_delegation, make_employee
from sgr_core.models import InstitutionalGoal, Period, Position, PositionItemGoal, ProjectItem
from django.core.exceptions import ValidationError

class FormulasTests(SimpleTestCase):
    def test_puntaje_proporcional(self):
        self.assertEqual(puntaje_item(razon_logro(45, 90), 25), Decimal("12.50"))

    def test_tope_de_120_por_ciento(self):
        self.assertEqual(puntaje_item(razon_logro(200, 90), 25), Decimal("30.00"))
        for razon, esperado in (("1.19", "119.00"), ("1.20", "120.00"), ("1.21", "120.00")):
            with self.subTest(razon=razon):
                self.assertEqual(puntaje_item(Decimal(razon), 100), Decimal(esperado))

    def test_meta_cero_cumple_si_hubo_algo(self):
        self.assertEqual(razon_logro(3, 0), Decimal("1"))
        self.assertEqual(razon_logro(0, 0), Decimal("0"))

    def test_semaforo(self):
        self.assertEqual(semaforo(Decimal("0.5"), Decimal("0.5")), "verde")
        self.assertEqual(semaforo(Decimal("0.35"), Decimal("0.5")), "amarillo")
        self.assertEqual(semaforo(Decimal("0.2"), Decimal("0.5")), "rojo")
        self.assertEqual(semaforo(Decimal("0"), Decimal("0")), "verde")


class CumplimientoTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        roles = ensure_roles()
        delegacion = make_delegation("Centro", "DEL01", color="#C62828")
        cls.periodo = Period.objects.create(
            name="Trimestre Oct-Dic 2026",
            start_date=date(2026, 10, 1), end_date=date(2026, 12, 31), quarter=4,
        )
        cargo = Position.objects.create(code="CAR02", name="Gestor Social")
        cls.item_a = ProjectItem.objects.create(code="MTX01", name="Atención social")
        cls.item_b = ProjectItem.objects.create(code="MTX05", name="Emergencia")
        PositionItemGoal.objects.create(position=cargo, item=cls.item_a, period=cls.periodo, weight=80, target_value=10)
        PositionItemGoal.objects.create(position=cargo, item=cls.item_b, period=cls.periodo, weight=20, target_value=0)

        cls.ana = make_employee("ana", "10.000.001-1", delegacion, roles["ROL04"],
                                first_name="Ana", last_name="Pérez")
        cls.ana.position = cargo
        cls.ana.save()
        meta = InstitutionalGoal.objects.create(name="Meta", weight=100, period=cls.periodo, delegation=delegacion)
        cls.tarea = Task.objects.create(goal=meta, title="Tarea", due_date=date(2026, 12, 1), assigned_to=cls.ana)

    def actividad(self, dia, item, validada=True, estado=Activity.Status.DONE,
                  contacto=("Vecina de prueba", "+56 9 1234 5678")):
        act = Activity.objects.create(
            task=self.tarea, name="Act", execution_date=dia, status=estado, item=item,
            contact_name=contacto[0], contact_phone=contacto[1],
        )
        Evidence.objects.create(activity=act, is_validated=validada)
        return act

    def test_solo_cuentan_actividades_realizadas_y_validadas(self):
        self.actividad(date(2026, 10, 5), self.item_a)
        self.actividad(date(2026, 10, 6), self.item_a, validada=False)
        self.actividad(date(2026, 10, 7), self.item_a, estado=Activity.Status.PENDING)
        Activity.objects.create(task=self.tarea, name="Sin ítem", execution_date=date(2026, 10, 8),
                                status=Activity.Status.DONE)
        self.assertEqual(logrado_por_item(self.ana, self.periodo), {self.item_a.pk: 1})

    def test_maximo_siete_actividades_por_dia(self):
        dia = date(2026, 10, 5)
        siguiente = date(2026, 10, 6)
        for _ in range(6):
            self.actividad(dia, self.item_a)
        fila = (dia, self.item_a.pk)
        self.assertEqual(registros_contados(self.ana, self.periodo), [fila] * 6)
        self.actividad(dia, self.item_a)
        self.assertEqual(registros_contados(self.ana, self.periodo), [fila] * 7)
        octava = self.actividad(dia, self.item_b)
        self.assertEqual(registros_contados(self.ana, self.periodo), [fila] * 7)
        self.actividad(siguiente, self.item_b)
        self.assertEqual(
            registros_contados(self.ana, self.periodo),
            [fila] * 7 + [(siguiente, self.item_b.pk)],
        )
        self.assertEqual(Activity.objects.filter(task=self.tarea).count(), 9)
        self.assertTrue(Activity.objects.filter(pk=octava.pk).exists())

    def test_actividades_fuera_del_trimestre_no_cuentan(self):
        self.actividad(date(2026, 9, 30), self.item_a)
        self.assertEqual(logrado_por_item(self.ana, self.periodo), {})

    def test_calculo_completo_con_meta_cero(self):
        for dia in range(5, 10):
            self.actividad(date(2026, 10, dia), self.item_a)   # 5 de 10 -> razón 0,5
        self.actividad(date(2026, 10, 12), self.item_b)        # emergencia: meta 0, cumple
        res = calcular_cumplimiento(self.ana, self.periodo, hoy=date(2026, 12, 31))
        por_item = {fila["item"].code: fila for fila in res["items"]}
        self.assertEqual(por_item["MTX01"]["puntaje"], Decimal("40.00"))
        self.assertEqual(por_item["MTX05"]["puntaje"], Decimal("20.00"))
        self.assertEqual(res["puntaje_total"], Decimal("60.00"))
        self.assertEqual(res["porcentaje"], Decimal("60.00"))
        self.assertEqual(res["semaforo"], "amarillo")

    def test_funcionario_sin_cargo_devuelve_resultado_vacio(self):
        sin_cargo = make_employee("sin", "10.000.009-9", self.ana.delegation, self.ana.role)
        res = calcular_cumplimiento(sin_cargo, self.periodo, hoy=date(2026, 12, 31))
        self.assertEqual(res["items"], [])

    def feedback(self, tipo, dia, archivo=None):
        return EmployeeFeedback.objects.create(
            employee=self.ana, kind=tipo, date=dia, description="Prueba", file=archivo,
        )

    def cinco_actividades(self):
        for dia in range(5, 10):
            self.actividad(date(2026, 10, dia), self.item_a)   # 5 de 10 -> 40 puntos
        self.actividad(date(2026, 10, 12), self.item_b)        # emergencia -> 20 puntos

    def test_felicitacion_sin_respaldo_no_suma(self):
        self.feedback(EmployeeFeedback.Kind.PRAISE, date(2026, 11, 2))
        res = calcular_cumplimiento(self.ana, self.periodo, hoy=date(2026, 12, 31))
        self.assertEqual(res["felicitaciones"], 0)
        self.assertEqual(res["bonus"], Decimal("0"))

    def test_felicitaciones_con_respaldo_tienen_tope_de_tres(self):
        self.cinco_actividades()
        for dia in range(1, 6):
            self.feedback(EmployeeFeedback.Kind.PRAISE, date(2026, 11, dia), "respaldos/2026/11/aviso.pdf")
        res = calcular_cumplimiento(self.ana, self.periodo, hoy=date(2026, 12, 31))
        self.assertEqual(res["felicitaciones"], 5)
        self.assertEqual(res["bonus"], Decimal("30"))
        self.assertEqual(res["puntaje_total"], Decimal("90.00"))

    def test_reclamo_resta_puntaje(self):
        self.cinco_actividades()
        self.feedback(EmployeeFeedback.Kind.COMPLAINT, date(2026, 11, 3))
        res = calcular_cumplimiento(self.ana, self.periodo, hoy=date(2026, 12, 31))
        self.assertEqual(res["reclamos"], 1)
        self.assertEqual(res["puntaje_total"], Decimal("40.00"))

    def test_el_puntaje_no_baja_de_cero(self):
        self.feedback(EmployeeFeedback.Kind.COMPLAINT, date(2026, 11, 3))
        res = calcular_cumplimiento(self.ana, self.periodo, hoy=date(2026, 12, 31))
        self.assertEqual(res["puntaje_total"], Decimal("0.00"))

    def test_registros_fuera_del_trimestre_no_cuentan(self):
        self.feedback(EmployeeFeedback.Kind.COMPLAINT, date(2026, 9, 1))
        res = calcular_cumplimiento(self.ana, self.periodo, hoy=date(2026, 12, 31))
        self.assertEqual(res["reclamos"], 0)

    def test_felicitacion_sin_archivo_no_pasa_la_validacion(self):
        registro = EmployeeFeedback(
            employee=self.ana, kind=EmployeeFeedback.Kind.PRAISE,
            date=date(2026, 11, 2), description="Sin archivo",
        )
        with self.assertRaises(ValidationError):
            registro.clean()

class TuboCumplimientoTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        roles = ensure_roles()
        cls.delegacion = make_delegation("Centro", "DEL01", color="#C62828")
        cls.periodo = Period.objects.create(
            name="Trimestre Oct-Dic 2026",
            start_date=date(2026, 10, 1), end_date=date(2026, 12, 31), quarter=4,
        )
        cargo = Position.objects.create(code="CAR02", name="Gestor Social")
        item = ProjectItem.objects.create(code="MTX06", name="Soluciones de ingresos al tubo")
        PositionItemGoal.objects.create(position=cargo, item=item, period=cls.periodo, weight=100, target_value="0.8")
        cls.ana = make_employee("ana", "10.000.001-1", cls.delegacion, roles["ROL04"],
                                first_name="Ana", last_name="Pérez")
        cls.ana.position = cargo
        cls.ana.save()

    def solicitud(self, estado, dia=date(2026, 11, 2), telefono="+56 9 1234 5678"):
        return TubeEntry.objects.create(
            delegation=self.delegacion, title="Solicitud", requester="JJVV", responsible=self.ana,
            request_date=dia, status=estado, contact_phone=telefono,
        )

    def calcular(self):
        return calcular_cumplimiento(self.ana, self.periodo, hoy=date(2026, 12, 31))

    def test_porcentaje_de_solicitudes_realizadas(self):
        for _ in range(3):
            self.solicitud(TubeEntry.Status.DONE)
        self.solicitud(TubeEntry.Status.PENDING)
        fila = self.calcular()["items"][0]
        self.assertEqual(fila["razon"], Decimal("0.9375"))      # 0,75 / 0,80
        self.assertEqual(fila["puntaje"], Decimal("93.75"))

    def test_realizada_sin_telefono_no_suma(self):
        # Nuevo requerimiento, punto 2: sin nombre y teléfono no hay puntuación.
        self.solicitud(TubeEntry.Status.DONE)
        self.solicitud(TubeEntry.Status.DONE, telefono="")
        fila = self.calcular()["items"][0]
        self.assertEqual(fila["razon"], Decimal("0.625"))       # 0,50 / 0,80

    def test_no_aplica_no_cuenta(self):
        self.solicitud(TubeEntry.Status.DONE)
        self.solicitud(TubeEntry.Status.NOT_APPLICABLE)
        fila = self.calcular()["items"][0]
        self.assertEqual(fila["puntaje"], Decimal("100.00") * Decimal("1.00") * Decimal("1.2"))

    def test_sin_solicitudes_no_penaliza(self):
        fila = self.calcular()["items"][0]
        self.assertEqual(fila["puntaje"], Decimal("100.00"))
        self.assertEqual(fila["logrado_txt"], "Sin solicitudes")

    def test_solicitudes_de_otro_trimestre_no_cuentan(self):
        self.solicitud(TubeEntry.Status.PENDING, dia=date(2026, 9, 1))
        fila = self.calcular()["items"][0]
        self.assertEqual(fila["logrado_txt"], "Sin solicitudes")

    def test_la_meta_del_tubo_no_se_ajusta_por_dias_libres(self):
        EmployeeDayOff.objects.create(
            employee=self.ana, kind="vacation",
            start_date=date(2026, 10, 5), end_date=date(2026, 10, 9),
        )
        fila = self.calcular()["items"][0]
        self.assertEqual(fila["meta"], Decimal("0.80"))
