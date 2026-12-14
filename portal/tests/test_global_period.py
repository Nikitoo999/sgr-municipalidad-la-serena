from datetime import date, timedelta
from decimal import Decimal
from io import BytesIO
from unittest.mock import patch

from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from openpyxl import load_workbook

from operaciones.models import Attention, Neighbor, Task, TubeEntry
from portal.tests.helpers import TEST_STORAGES, ensure_roles, make_delegation, make_employee, make_user
from sgr_core.models import (
    AttentionSubtype, AttentionType, InstitutionalGoal, Period, Position, PositionItemGoal, ProjectItem,
)


@override_settings(STORAGES=TEST_STORAGES)
class GlobalPeriodTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = make_user("period-admin", is_superuser=True)
        cls.delegation = make_delegation("Centro", "DEL01")
        cls.other_delegation = make_delegation("La Pampa", "DEL02")
        cls.old = Period.objects.create(
            name="Trimestre anterior vacío", start_date=date(2026, 4, 1),
            end_date=date(2026, 6, 30), quarter=2, status="Cerrado",
        )
        cls.previous = Period.objects.create(
            name="Trimestre anterior", start_date=date(2026, 7, 1),
            end_date=date(2026, 9, 30), quarter=3, status="Cerrado",
        )
        cls.current = Period.objects.create(
            name="Trimestre vigente", start_date=date(2026, 10, 1),
            end_date=date(2026, 12, 31), quarter=4, status="En curso",
        )
        cls.goal = InstitutionalGoal.objects.create(
            name="Meta anterior", weight=100, period=cls.previous, delegation=cls.delegation,
        )
        cls.late_task = Task.objects.create(
            goal=cls.goal, title="Tarea pendiente de septiembre", due_date=date(2026, 9, 30),
        )
        cls.late_tube = TubeEntry.objects.create(
            delegation=cls.delegation, title="Solicitud atrasada de septiembre", requester="Vecina",
            request_date=date(2026, 9, 28), due_date=date(2026, 9, 30),
        )

    def setUp(self):
        self.client.force_login(self.admin)
        today = patch("portal.period_context.timezone.localdate", return_value=date(2026, 10, 15))
        today.start()
        self.addCleanup(today.stop)

    def select(self, period):
        response = self.client.post(reverse("switch_period"), {"period": period.pk})
        self.assertRedirects(response, reverse("home"), fetch_redirect_response=False)

    def test_switch_persists_and_displays_selected_name(self):
        self.select(self.previous)
        for route in ("home", "tasks", "goals", "achievements", "reports", "reports_charts", "tubes"):
            with self.subTest(route=route):
                response = self.client.get(reverse(route))
                self.assertEqual(response.context["sgr_active_period"], self.previous)
                self.assertContains(response, 'id="periodSel"')
                self.assertContains(
                    response, f'<option value="{self.previous.pk}" selected>{self.previous.name}</option>',
                    html=True,
                )
        self.assertEqual(self.client.get(reverse("switch_period")).status_code, 405)
        self.client.post(reverse("switch_period"), {"period": "9999999999999999999"})
        self.assertEqual(self.client.get(reverse("home")).context["sgr_active_period"], self.previous)

    def test_switch_preserves_screen_and_filters_after_a_legacy_period_selection(self):
        path = reverse("reports")
        response = self.client.get(path, {"period": self.previous.pk, "page": 2, "q": "centro"})
        destination = f"{path}?q=centro"
        self.assertContains(response, f'name="next" value="{destination}"')
        response = self.client.post(
            reverse("switch_period"), {"period": self.current.pk, "next": destination}, follow=True,
        )
        self.assertRedirects(response, destination)
        self.assertEqual(response.context["periodo"], self.current)

    def test_initial_selection_after_early_closure(self):
        Period.objects.filter(pk=self.current.pk).update(status="Cerrado")
        following = Period.objects.create(
            name="Siguiente", start_date=date(2026, 12, 20), end_date=date(2027, 2, 12),
            quarter=4, status="En curso",
        )
        self.assertEqual(self.client.get(reverse("home")).context["sgr_active_period"], following)

    def test_home_rhythm_and_kpis_follow_the_global_selector(self):
        employee = make_employee("gestor-ritmo", "16.000.001-6", self.delegation, ensure_roles()["ROL04"])
        employee.position = Position.objects.create(code="CAR99", name="Gestión territorial")
        employee.save(update_fields=["position"])
        item = ProjectItem.objects.create(name="Atenciones de terreno")
        attention_type = AttentionType.objects.create(name="Consulta")
        subtype = AttentionSubtype.objects.create(name="Consulta general", attention_type=attention_type)
        neighbor = Neighbor.objects.create(identifier="16.000.002-4", full_name="Vecina Demo", phone="+56912345678")

        for period, total in ((self.previous, 1), (self.current, 2)):
            PositionItemGoal.objects.create(
                period=period, position=employee.position, item=item, weight=100, target_value=2,
            )
            for offset in range(total):
                day = period.start_date + timedelta(days=offset)
                attention = Attention.objects.create(
                    neighbor=neighbor, delegation=self.delegation, responsible=employee.user,
                    attention_type=attention_type, attention_subtype=subtype, item=item,
                    description="Consulta registrada", validation_status="approved",
                )
                Attention.alive.filter(pk=attention.pk).update(
                    created_at=timezone.make_aware(timezone.datetime.combine(day, timezone.datetime.min.time()))
                )
        for _ in range(2):
            TubeEntry.objects.create(
                delegation=self.delegation, title="Solicitud vigente", requester="Vecina",
                request_date=self.current.start_date,
            )

        for period, count, progress, elapsed in (
            (self.current, 2, Decimal("100.0"), 11),
            (self.previous, 1, Decimal("50.0"), 66),
        ):
            with self.subTest(period=period.name):
                response = self.client.post(reverse("switch_period"), {"period": period.pk}, follow=True)
                self.assertEqual(response.context["sgr_active_period"], period)
                self.assertContains(
                    response, f'<h2 id="ritmoTitle" style="margin:0">Ritmo del período · {period.name}</h2>',
                    html=True,
                )
                self.assertEqual(response.context["ritmo"]["periodo"], period)
                self.assertEqual(response.context["ritmo"]["dia_actual"], elapsed)
                self.assertEqual(response.context["ritmo"]["real_pct"], progress)
                self.assertEqual(response.context["kpis"]["atenciones"], count)
                self.assertEqual(response.context["kpis"]["tubos_activos"], count)
                self.assertEqual(
                    response.context["kpis"]["pendientes"],
                    response.context["kpis"]["atenciones"] + response.context["kpis"]["tubos_activos"],
                )
                self.assertContains(response, "Atenciones y tubos abiertos")

    def test_open_records_from_previous_periods_stay_visible_with_current_work(self):
        future_task = Task.objects.create(goal=self.goal, title="Plazo futuro", due_date=date(2026, 10, 31))
        Task.objects.create(
            goal=self.goal, title="Tarea completada", due_date=date(2026, 9, 30), status="Completada",
        )
        def tube(delegation, requested, due, status):
            return TubeEntry.objects.create(
                delegation=delegation, title="Solicitud de prueba", requester="Vecina",
                request_date=requested, due_date=due, status=status,
            )

        oldest = tube(self.delegation, date(2026, 6, 29), date(2026, 6, 30), "received")
        tube(self.delegation, date(2026, 9, 29), date(2026, 9, 30), "done")
        future = tube(self.delegation, date(2026, 9, 29), date(2026, 10, 30), "pending")
        tube(self.other_delegation, date(2026, 9, 29), date(2026, 9, 30), "pending")

        self.client.post(reverse("switch_delegation"), {"delegation": self.delegation.pk})
        self.select(self.current)
        self.assertEqual(self.client.get(reverse("tasks")).context["tareas"], [self.late_task, future_task])
        params = {"vista": "planilla", "delegacion": self.delegation.pk}
        self.assertEqual(list(self.client.get(reverse("tubes"), params).context["pagina"]),
                         [oldest, self.late_tube, future])
        self.assertEqual(self.client.get(reverse("home")).context["kpis"]["tubos_activos"], 0)

        own = tube(self.delegation, self.current.start_date, None, "received")
        self.assertEqual(self.client.get(reverse("tasks")).context["tareas"], [self.late_task, future_task])
        records = list(self.client.get(reverse("tubes"), params).context["pagina"])
        self.assertEqual(records[:2], [oldest, self.late_tube])
        self.assertCountEqual(records[2:], [own, future])
        self.assertEqual(self.client.get(reverse("home")).context["kpis"]["tubos_activos"], 1)

    def test_old_empty_keeps_selector_and_shows_no_records(self):
        self.select(self.old)
        for route in ("home", "tasks", "goals", "achievements", "reports", "reports_charts", "tubes"):
            with self.subTest(route=route):
                response = self.client.get(reverse(route))
                self.assertContains(response, "Sin registros")
                self.assertContains(response, 'id="periodSel"')
                self.assertNotContains(response, self.late_task.title)
                self.assertNotContains(response, self.late_tube.title)

    def test_attention_list_and_home_counts_follow_the_selected_period(self):
        attention_type = AttentionType.objects.create(name="Consulta")
        subtype = AttentionSubtype.objects.create(name="Consulta general", attention_type=attention_type)
        neighbor = Neighbor.objects.create(identifier="16.000.001-6", full_name="Vecina")
        numbers = []
        for day in (date(2026, 9, 30), date(2026, 10, 1)):
            attention = Attention.objects.create(
                neighbor=neighbor, delegation=self.delegation, responsible=self.admin,
                attention_type=attention_type, attention_subtype=subtype, description="Consulta",
            )
            Attention.alive.filter(pk=attention.pk).update(
                created_at=timezone.make_aware(timezone.datetime.combine(day, timezone.datetime.min.time()))
            )
            numbers.append(attention.number)

        self.select(self.current)
        response = self.client.get(reverse("attentions"))
        self.assertContains(response, numbers[1])
        self.assertNotContains(response, numbers[0])
        export = self.client.get(reverse("attentions_export"))
        self.assertEqual(export.status_code, 200)
        workbook = load_workbook(BytesIO(export.content))
        self.addCleanup(workbook.close)
        exported_numbers = [row[0] for row in workbook.active.iter_rows(min_row=2, values_only=True)]
        self.assertEqual(exported_numbers, [numbers[1]])
        self.assertEqual(self.client.get(reverse("home")).context["stat_registered"], 1)

        self.select(self.old)
        self.assertContains(self.client.get(reverse("attentions")), "Sin registros")
        self.assertEqual(self.client.get(reverse("home")).context["stat_registered"], 0)
