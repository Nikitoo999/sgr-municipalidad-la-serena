from datetime import date
from decimal import Decimal
from unittest.mock import patch

from django.test import TestCase, override_settings
from django.urls import reverse

from operaciones.calculos import calcular_cumplimiento, dias_libres, factor_ajuste, registros_contados, semaforo
from operaciones.models import (
    Activity, EmployeeDayOff, EmployeeFeedback, EmployeeGoalAssignment, Evidence, PeriodTransfer, Task, TubeEntry,
)
from operaciones.periodos import cerrar_trimestre
from portal.dashboard import serie_ritmo
from sgr_core.models import InstitutionalGoal, MeasurementItem, Period, Position, PositionItemGoal, ProjectItem, RolePermission

from .helpers import TEST_STORAGES, ensure_roles, make_delegation, make_employee, make_user


@override_settings(STORAGES=TEST_STORAGES)
class MetasDashboardTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        roles = ensure_roles()
        cls.admin = make_user("admin-metas", is_staff=True, is_superuser=True)
        cls.d1 = make_delegation("Centro", "DEL01")
        cls.d2 = make_delegation("La Pampa", "DEL05")
        cls.d3 = make_delegation("Rural", "DEL06")
        cls.coord = make_employee("coord-metas", "10.000.001-1", cls.d1, roles["ROL02"])
        cls.coord.authorized_delegations.add(cls.d1, cls.d2)
        cls.delegado = make_employee("delegado-metas", "10.000.002-2", cls.d1, roles["ROL03"])
        cls.ana = make_employee("ana-metas", "10.000.003-3", cls.d1, roles["ROL04"], first_name="Ana Gestión")
        cls.bea = make_employee("bea-metas", "10.000.004-4", cls.d1, roles["ROL04"], first_name="Bea Gestión")
        cls.ines = make_employee("ines-metas", "10.000.005-5", cls.d2, roles["ROL04"], first_name="Inés Pampa")
        cls.otra = make_employee("otra-metas", "10.000.006-6", cls.d3, roles["ROL04"], first_name="Emma Rural")
        cls.period = Period.objects.create(
            name="Trimestre de prueba", start_date=date(2026, 10, 1), end_date=date(2026, 12, 31), quarter=4,
        )
        cls.next_period = Period.objects.create(
            name="Siguiente trimestre", start_date=date(2027, 1, 1), end_date=date(2027, 3, 31), quarter=1,
        )
        cls.position = Position.objects.create(code="CAR02", name="Gestor territorial")
        for employee in (cls.ana, cls.bea, cls.ines, cls.otra):
            employee.position = cls.position
            employee.save(update_fields=["position"])
        cls.item = ProjectItem.objects.create(code="MTX01", name="Visitas contabilizadas", requires_contact=True)
        cls.matrix = PositionItemGoal.objects.create(
            position=cls.position, item=cls.item, period=cls.period, target_value=10, weight=100,
        )
        cls.goal = InstitutionalGoal.objects.create(
            name="Plan de trabajo territorial", period=cls.period, delegation=cls.d1,
        )
        cls.task = Task.objects.create(
            goal=cls.goal, title="Seguimiento de visitas", assigned_to=cls.ana, due_date=date(2026, 10, 30),
        )

    def _goal_data(self, **updates):
        return {
            "name": "Meta de cobertura", "weight": "20.50", "period": self.period.pk, "delegation": self.d1.pk,
            "items-TOTAL_FORMS": 1, "items-INITIAL_FORMS": 0, "items-0-name": "Visitas",
            "items-0-unit_of_measure": "visitas", "items-0-baseline": "0", "items-0-target_value": "25",
            **updates,
        }

    def _assignment(self, **updates):
        return self.client.post(reverse("goal_assignment"), {
            "period": self.period.pk, "position": self.position.pk, "delegation": self.d1.pk,
            "employee": self.ana.pk, **updates,
        })

    def _activity(self, day, *, phone="123", approved=True):
        activity = Activity.objects.create(
            name="Visita", task=self.task, item=self.item, execution_date=date(2026, 10, day),
            status=Activity.Status.DONE, contact_name="Vecina", contact_phone=phone,
        )
        Evidence.objects.create(activity=activity, is_validated=approved)
        return activity

    def test_crud_institucional_con_indicador_y_desactivacion_logica(self):
        self.client.force_login(self.admin)
        self.assertContains(self.client.get(reverse("goals")), "Nueva meta")
        create = reverse("institutional_goal_create")
        self.assertEqual(self.client.post(create, self._goal_data(**{"items-0-target_value": "0"})).status_code, 400)
        self.assertFalse(InstitutionalGoal.objects.filter(name="Meta de cobertura").exists())
        self.assertEqual(self.client.post(create, self._goal_data()).status_code, 302)
        goal = InstitutionalGoal.alive.get(name="Meta de cobertura")
        item = goal.measurement_items.get()
        detail = reverse("institutional_goal_detail", args=[goal.pk])
        self.assertContains(self.client.get(detail), "Visitas")
        self.assertEqual(item.target_value, Decimal("25"))
        edit = reverse("institutional_goal_edit", args=[goal.pk])
        self.assertEqual(self.client.post(edit, self._goal_data(**{
            "weight": "35", "items-INITIAL_FORMS": 1, "items-0-id": item.pk, "items-0-target_value": "0.01",
            "period": self.next_period.pk,
        })).status_code, 302)
        item.refresh_from_db()
        goal.refresh_from_db()
        self.assertEqual((goal.period_id, goal.weight, item.target_value), (self.period.pk, 35, Decimal("0.01")))
        disable = reverse("institutional_goal_disable", args=[goal.pk])
        self.assertEqual(self.client.get(disable).status_code, 405)
        self.assertEqual(self.client.post(disable).status_code, 302)
        self.assertFalse(InstitutionalGoal.alive.filter(pk=goal.pk).exists())
        self.assertContains(self.client.get(detail), "Desactivada")
        self.assertTrue(goal.measurement_items.filter(pk=item.pk).exists())

    def test_filtro_delegacion_aplica_a_tarjetas_y_funcionarios(self):
        other_goal = InstitutionalGoal.objects.create(
            name="Plan de La Pampa", period=self.period, delegation=self.d2,
        )
        self.client.force_login(self.coord.user)
        url = reverse("goals")
        page = self.client.get(url, {"periodo": self.period.pk, "delegacion": self.d2.pk})
        self.assertEqual(list(page.context["institutional_goals"]), [other_goal])
        self.assertEqual([row["empleado"] for row in page.context["filas"]], [self.ines])
        self.assertNotContains(page, "Plan de trabajo territorial")
        self.assertNotContains(page, "+ Nueva meta")
        self.assertEqual(self.client.get(url, {"delegacion": self.d3.pk}).status_code, 403)
        all_page = self.client.get(url, {"periodo": self.period.pk, "delegacion": "todas"})
        self.assertCountEqual(list(all_page.context["institutional_goals"]), [self.goal, other_goal])
        self.assertNotContains(all_page, "Emma Rural")

    def test_estado_de_funcionarios_y_modal_de_asignacion(self):
        self.delegado.position = Position.objects.create(code="CAR01", name="Delegado", is_evaluated=False)
        self.delegado.save(update_fields=["position"])
        self.ines.position = Position.objects.create(code="CAR99", name="Cargo sin matriz")
        self.ines.save(update_fields=["position"])
        self.client.force_login(self.admin)
        page = self.client.get(reverse("goals"), {"periodo": self.period.pk})
        for status in ("No evaluable", "Sin metas asignadas", "Matriz del cargo"):
            self.assertContains(page, status)
        url = reverse("goal_assignment") + f"?modal=1&funcionario={self.ana.pk}"
        assignment = self.client.get(url)
        self.assertEqual(assignment.headers["X-Frame-Options"], "SAMEORIGIN")
        self.assertEqual(assignment.context["form"]["employee"].value(), self.ana.pk)
        assigned = self.client.post(url, {
            "period": self.period.pk, "position": self.position.pk, "delegation": self.d1.pk, "employee": self.ana.pk,
        })
        self.assertTemplateUsed(assigned, "portal/modal_done.html")
        self.assertEqual(EmployeeGoalAssignment.objects.get().employee, self.ana)

    def test_modal_de_creacion_conserva_errores_y_actualiza_el_listado(self):
        self.client.force_login(self.admin)
        url = reverse("institutional_goal_create") + f"?modal=1&delegacion={self.d1.pk}"
        form = self.client.get(url)
        self.assertEqual(form.context["form"]["delegation"].value(), self.d1.pk)
        invalid = self.client.post(url, self._goal_data(**{"items-0-target_value": "0"}))
        self.assertContains(invalid, 'data-has-errors="1"', status_code=400)
        self.assertEqual(invalid.context["form"]["name"].value(), "Meta de cobertura")
        saved = self.client.post(url, self._goal_data())
        self.assertTemplateUsed(saved, "portal/modal_done.html")
        self.assertContains(saved, f"/metas-institucionales/?periodo={self.period.pk}")
        self.assertTrue(InstitutionalGoal.alive.filter(name="Meta de cobertura").exists())

    def test_meta_con_tareas_y_meta_cerrada_conservan_sus_datos(self):
        self.client.force_login(self.admin)
        disable = reverse("institutional_goal_disable", args=[self.goal.pk])
        self.assertEqual(self.client.post(disable).status_code, 302)
        self.assertTrue(InstitutionalGoal.alive.filter(pk=self.goal.pk).exists())
        indicator = MeasurementItem.objects.create(
            goal=self.goal, name="Visitas", unit_of_measure="visitas", baseline=0, target_value=10,
        )
        edit = reverse("institutional_goal_edit", args=[self.goal.pk])
        data = self._goal_data(**{"items-INITIAL_FORMS": 1, "items-0-id": indicator.pk})
        self.assertEqual(self.client.post(edit, {**data, "items-0-target_value": "12.00"}).status_code, 302)
        self.goal.refresh_from_db()
        indicator.refresh_from_db()
        self.assertEqual((self.goal.name, indicator.target_value), ("Meta de cobertura", Decimal("12.00")))

        cerrar_trimestre(self.period, self.next_period, self.admin)
        closed = self.client.get(edit)
        self.assertContains(closed, "Período cerrado")
        self.assertNotContains(closed, "Guardar meta")
        rejected = {**data, "name": "Edición fuera de período", "items-0-target_value": "13.00"}
        self.assertEqual(self.client.post(edit, rejected).status_code, 404)
        self.assertEqual(self.client.post(disable).status_code, 404)
        self.goal.refresh_from_db()
        indicator.refresh_from_db()
        self.assertEqual((self.goal.name, indicator.target_value), ("Meta de cobertura", Decimal("12.00")))

    def test_matriz_valida_precision_y_conserva_fila_desactivada(self):
        self.client.force_login(self.admin)
        url = reverse("position_goals", args=[self.position.pk])
        data = {"periodo": self.period.pk, f"weight_{self.matrix.pk}": "100"}
        for target in ("0", "NaN", "Infinity", "12.345", "999999999"):
            with self.subTest(target=target):
                self.client.post(url, {**data, f"target_{self.matrix.pk}": target})
                self.matrix.refresh_from_db()
                self.assertEqual(self.matrix.target_value, 10)
        self.client.post(url, {**data, f"delete_{self.matrix.pk}": "1"})
        self.assertFalse(PositionItemGoal.alive.filter(pk=self.matrix.pk).exists())
        self.assertTrue(PositionItemGoal.objects.filter(pk=self.matrix.pk).exists())

    def test_asignacion_individual_masiva_idempotente_y_precedencia(self):
        self.client.force_login(self.admin)
        self.assertEqual(self._assignment().status_code, 302)
        self.matrix.target_value = 15
        self.matrix.save()
        self.assertEqual(self._assignment(employee="", bulk="on").status_code, 302)
        self.assertEqual(self._assignment(employee="", bulk="on").status_code, 302)
        self.assertEqual(
            dict(EmployeeGoalAssignment.objects.values_list("employee_id", "target_value")),
            {self.ana.pk: Decimal("10"), self.bea.pk: Decimal("15")},
        )
        result = calcular_cumplimiento(self.ana, self.period, self.period.end_date)
        self.assertEqual(result["items"][0]["meta"], Decimal("10"))
        self.assertTrue(result["asignado"])
        cerrar_trimestre(self.period, self.next_period, self.admin)
        self.assertEqual(self._assignment(employee="", bulk="on").status_code, 200)
        self.assertEqual(EmployeeGoalAssignment.objects.count(), 2)

    def test_permisos_de_escritura_y_alcance_territorial(self):
        remote_goal = InstitutionalGoal.objects.create(name="Plan Rural", period=self.period, delegation=self.d3)
        self.client.force_login(self.coord.user)
        self.assertEqual(self._assignment().status_code, 403)
        self.assertEqual(self.client.get(reverse("institutional_goal_detail", args=[remote_goal.pk])).status_code, 404)
        RolePermission.objects.create(role=self.coord.role, module="goals", action="edit")
        self.assertEqual(self._assignment(delegation=self.d3.pk, employee="", bulk="on").status_code, 200)
        self.assertEqual(self._assignment(employee=self.ines.pk).status_code, 200)
        self.assertFalse(EmployeeGoalAssignment.objects.exists())
        self.assertEqual(self._assignment(delegation=self.d2.pk, employee=self.ines.pk).status_code, 302)
        self.assertEqual(EmployeeGoalAssignment.objects.get().employee_id, self.ines.pk)
        self.client.force_login(self.ana.user)
        self.assertEqual(self._assignment().status_code, 403)
        self.assertEqual(self.client.get(reverse("institutional_goal_create")).status_code, 403)

    def test_deduplicacion_elegibilidad_y_corte_temporal(self):
        activity = self._activity(5)
        Evidence.objects.create(activity=activity, is_validated=True)
        self._activity(5, phone="  ")
        self._activity(5, approved=False)
        self._activity(6)
        EmployeeFeedback.objects.create(
            employee=self.ana, date=date(2026, 10, 6), kind=EmployeeFeedback.Kind.COMPLAINT,
        )
        self.assertEqual(registros_contados(self.ana, self.period), [
            (date(2026, 10, 5), self.item.pk), (date(2026, 10, 6), self.item.pk),
        ])
        result = calcular_cumplimiento(self.ana, self.period, date(2026, 10, 5))
        self.assertEqual(result["items"][0]["logrado"], 1)
        self.assertEqual(result["reclamos"], 0)

    def test_tope_global_aun_con_bonificaciones(self):
        for day in (5, 6):
            for _ in range(8):
                self._activity(day)
        EmployeeFeedback.objects.create(
            employee=self.ana, date=date(2026, 10, 7), kind=EmployeeFeedback.Kind.PRAISE,
            file="respaldos/prueba.pdf",
        )
        result = calcular_cumplimiento(self.ana, self.period, self.period.end_date)
        self.assertEqual(result["items"][0]["logrado"], 14)
        self.assertEqual(result["items"][0]["puntaje"], Decimal("120.00"))
        self.assertEqual(result["bonus"], Decimal("10"))
        self.assertEqual(result["porcentaje"], Decimal("120.00"))

    def test_grafico_incluye_aprobacion_antes_del_inicio_del_periodo_activado(self):
        activity = self._activity(5)
        Activity.objects.filter(pk=activity.pk).update(
            approved_period=self.period, approved_on=date(2026, 9, 29), credited_employee=self.ana,
        )
        self.assertEqual(serie_ritmo([self.ana], self.period, self.period.end_date)["real_final"], Decimal("10.0"))

    def test_ausencias_solapadas_y_limites_del_semaforo(self):
        self.period.start_date, self.period.end_date = date(2026, 10, 5), date(2026, 10, 9)
        self.assertEqual(dias_libres(self.ana, self.period), set())
        self.assertEqual(factor_ajuste(self.ana, self.period), Decimal("1"))
        control = calcular_cumplimiento(self.ana, self.period, date(2026, 10, 8))
        self.assertEqual(control["items"][0]["meta"], Decimal("10.00"))
        for start, end in ((5, 6), (6, 7)):
            EmployeeDayOff.objects.create(
                employee=self.ana, kind=EmployeeDayOff.Kind.VACATION,
                start_date=date(2026, 10, start), end_date=date(2026, 10, end),
            )
        self.assertEqual(dias_libres(self.ana, self.period), {date(2026, 10, day) for day in (5, 6, 7)})
        self.assertEqual(factor_ajuste(self.ana, self.period), Decimal("0.40"))
        result = calcular_cumplimiento(self.ana, self.period, date(2026, 10, 8))
        self.assertEqual(
            (result["libres"], result["items"][0]["meta"], result["esperado"]),
            (3, Decimal("4.00"), Decimal("0.5")),
        )
        self.assertEqual(semaforo(Decimal("0.2999"), Decimal("0.5")), "rojo")
        self.assertEqual(semaforo(Decimal("0.3"), Decimal("0.5")), "amarillo")
        self.assertEqual(semaforo(Decimal("0.5"), Decimal("0.5")), "verde")
        self.assertEqual(semaforo(Decimal("0"), Decimal("0")), "verde")

    def test_cierre_conserva_resultado_nombre_y_alcance_historico(self):
        approved = self._activity(5)
        Activity.objects.filter(pk=approved.pk).update(
            approved_period=self.period, approved_on=date(2026, 10, 5), credited_employee=self.ana,
        )
        self._activity(8)
        with patch("operaciones.resultados_metas.timezone.localdate", return_value=date(2026, 10, 6)):
            cerrar_trimestre(self.period, self.next_period, self.admin)
        self.period.refresh_from_db()
        self.next_period.refresh_from_db()
        self.assertIsNotNone(self.next_period.activated_at)
        transfer = PeriodTransfer.objects.get(origin=self.period, tube__source_task=self.task)
        self.assertEqual((transfer.destination_id, transfer.tube.carried_to_period_id),
                         (self.next_period.pk, self.next_period.pk))
        initial = calcular_cumplimiento(self.ana, self.period, self.period.end_date, delegation_id=self.d1.pk)
        self.assertEqual(initial["porcentaje"], Decimal("10.00"))
        self.assertEqual(initial["registros"], [(date(2026, 10, 5), self.item.pk)])
        self.ana.delegation = self.d3
        self.ana.position = None
        self.ana.save()
        ProjectItem.objects.filter(pk=self.item.pk).update(name="Nombre posterior")
        Evidence.objects.filter(activity__task=self.task).update(is_validated=False)
        result = calcular_cumplimiento(self.ana, self.period, self.period.end_date, delegation_id=self.d1.pk)
        self.assertEqual(result["porcentaje"], initial["porcentaje"])
        self.assertEqual(result["items"][0]["item"].name, "Visitas contabilizadas")
        self.assertEqual(result["registros"], initial["registros"])
        self.assertFalse(calcular_cumplimiento(self.ana, self.period, delegation_id=self.d3.pk)["items"])
        self.client.force_login(self.delegado.user)
        page = self.client.get(reverse("home"), {"periodo": self.period.pk})
        self.assertContains(page, "Ana Gestión")
        self.assertContains(page, "10,0")

    def test_dashboard_por_rol_filtro_y_compromisos_propios(self):
        self._activity(5)
        for title, employee in (("Visita propia urgente", self.ana), ("Visita de otra persona", self.bea)):
            TubeEntry.objects.create(
                title=title, delegation=self.d1, responsible=employee, requester="Vecina",
                request_date=date(2026, 10, 2), due_date=date(2026, 10, 30), priority=True,
            )
        home = reverse("home")
        self.client.force_login(self.admin)
        admin_page = self.client.get(home, {"periodo": self.period.pk})
        self.assertContains(admin_page, "Estado del período de medición")
        self.assertEqual({row["name"] for row in admin_page.context["dashboard_comparison"]}, {"Centro", "La Pampa", "Rural"})
        self.client.force_login(self.coord.user)
        coord_page = self.client.get(home, {"periodo": self.period.pk})
        self.assertContains(coord_page, "Comparación de delegaciones")
        self.assertEqual({row["name"] for row in coord_page.context["dashboard_comparison"]}, {"Centro", "La Pampa"})
        self.client.force_login(self.delegado.user)
        delegate_page = self.client.get(home, {"periodo": self.period.pk})
        self.assertContains(delegate_page, "Ana Gestión")
        self.assertNotContains(delegate_page, "Inés Pampa")
        self.client.force_login(self.ana.user)
        staff_page = self.client.get(home, {"periodo": self.period.pk})
        self.assertContains(staff_page, "Visitas contabilizadas")
        self.assertContains(staff_page, "Visita propia urgente")
        self.assertContains(staff_page, "Registros abiertos con prioridad")
        self.assertNotContains(staff_page, "Visita de otra persona")
        self.assertNotContains(staff_page, "Ver gráficos y ritmo")
        compliance = self.client.get(reverse("achievements"), {"periodo": self.period.pk})
        self.assertContains(compliance, "Cumplimiento:")
        self.assertNotContains(compliance, "Puntaje del equipo")
        next_page = self.client.get(home, {"periodo": self.next_period.pk})
        self.assertNotContains(next_page, "Visitas contabilizadas")
        self.assertEqual(next_page.context["ritmo"]["periodo"], self.next_period)
