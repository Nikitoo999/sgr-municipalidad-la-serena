from datetime import date, timedelta
from decimal import Decimal

from django.core.management import call_command
from django.test import TestCase

from operaciones.calculos import calcular_cumplimiento, puntaje_item, razon_logro
from operaciones.management.commands.seed_metas_cargos import ITEMS, ITEMS_INTERNOS, METAS
from operaciones.models import Activity, Evidence, ReviewStatus, Task, TubeEntry
from portal.tests.helpers import ensure_roles, make_delegation, make_employee
from sgr_core.models import InstitutionalGoal, Period, Position, PositionItemGoal, ProjectItem


class SeededMatrixKpiTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        roles = ensure_roles()
        cls.delegation = make_delegation("Centro KPI", "KPI")
        for code in METAS:
            Position.objects.create(code=code, name=f"Cargo {code}")
        call_command("seed_metas_cargos", verbosity=0)
        cls.period = Period.objects.get(name="Trimestre Oct-Dic 2026")
        cls.employees = {}
        for index, code in enumerate(METAS, start=1):
            employee = make_employee(
                f"kpi-{code.lower()}",
                f"77.777.777-{index}",
                cls.delegation,
                roles["ROL04"],
            )
            employee.position = Position.objects.get(code=code)
            employee.save(update_fields=["position"])
            cls.employees[code] = employee

    def _activity(self, task, item, execution_date, *, contact=True, validated=True):
        activity = Activity.objects.create(
            task=task,
            name=f"Actividad {item.code}",
            execution_date=execution_date,
            status=Activity.Status.DONE,
            item=item,
            contact_name="Contacto QA" if contact else "",
            contact_phone="555-0100" if contact else "",
        )
        Evidence.objects.create(
            activity=activity,
            is_validated=validated,
            review_status=ReviewStatus.APPROVED if validated else ReviewStatus.PENDING,
        )
        return activity

    def test_seeded_kpis_use_shared_eligibility_weight_and_period_rules(self):
        configured_items = set()
        for cargo_code, item_specs in METAS.items():
            total_weight = sum((Decimal(str(weight)) for _, weight, _ in item_specs), Decimal("0"))
            expected_total = Decimal("85") if cargo_code == "CAR06" else Decimal("100")
            self.assertEqual(total_weight, expected_total, cargo_code)
            configured_items.update(code for code, _, _ in item_specs)
        self.assertEqual(configured_items, set(ITEMS))

        for cargo_code, item_specs in METAS.items():
            employee = self.employees[cargo_code]
            task_goal = InstitutionalGoal.objects.create(
                name=f"Plan de prueba {cargo_code}",
                period=self.period,
                delegation=self.delegation,
            )
            task = Task.objects.create(
                goal=task_goal,
                title=f"Tarea {cargo_code}",
                due_date=self.period.end_date,
                assigned_to=employee,
            )
            for index, (item_code, expected_weight, expected_target) in enumerate(item_specs):
                with self.subTest(cargo=cargo_code, item=item_code):
                    matrix = PositionItemGoal.objects.get(
                        position=employee.position,
                        period=self.period,
                        item__code=item_code,
                    )
                    self.assertEqual(matrix.weight, Decimal(str(expected_weight)))
                    self.assertEqual(matrix.target_value, Decimal(str(expected_target)))
                    item = ProjectItem.objects.get(code=item_code)

                    if item_code == "MTX06":
                        TubeEntry.objects.create(
                            delegation=self.delegation,
                            title=f"Solicitud realizada {cargo_code}",
                            requester="Solicitante QA",
                            responsible=employee,
                            request_date=self.period.start_date + timedelta(days=index + 1),
                            status=TubeEntry.Status.DONE,
                            contact_phone="555-0101",
                        )
                        TubeEntry.objects.create(
                            delegation=self.delegation,
                            title=f"Solicitud pendiente {cargo_code}",
                            requester="Solicitante QA",
                            responsible=employee,
                            request_date=self.period.start_date + timedelta(days=index + 2),
                            status=TubeEntry.Status.PENDING,
                            contact_phone="555-0101",
                        )
                        TubeEntry.objects.create(
                            delegation=self.delegation,
                            title=f"Sin contacto {cargo_code}",
                            requester="Solicitante QA",
                            responsible=employee,
                            request_date=self.period.start_date + timedelta(days=index + 3),
                            status=TubeEntry.Status.DONE,
                        )
                        TubeEntry.objects.create(
                            delegation=self.delegation,
                            title=f"No aplica {cargo_code}",
                            requester="Solicitante QA",
                            responsible=employee,
                            request_date=self.period.start_date + timedelta(days=index + 4),
                            status=TubeEntry.Status.NOT_APPLICABLE,
                            contact_phone="555-0101",
                        )
                        TubeEntry.objects.create(
                            delegation=self.delegation,
                            title=f"Solicitud fuera del período {cargo_code}",
                            requester="Solicitante QA",
                            responsible=employee,
                            request_date=self.period.start_date - timedelta(days=1),
                            status=TubeEntry.Status.DONE,
                            contact_phone="555-0101",
                        )
                    else:
                        day = self.period.start_date + timedelta(days=index * 3 + 1)
                        approved = self._activity(task, item, day)
                        Evidence.objects.create(
                            activity=approved,
                            is_validated=True,
                            review_status=ReviewStatus.APPROVED,
                        )
                        self._activity(
                            task,
                            item,
                            day + timedelta(days=1),
                            validated=False,
                        )
                        self._activity(
                            task,
                            item,
                            day + timedelta(days=2),
                            contact=False,
                        )
                        self._activity(
                            task,
                            item,
                            self.period.start_date - timedelta(days=1),
                        )

            result = calcular_cumplimiento(
                employee,
                self.period,
                self.period.end_date,
                delegation_id=self.delegation.pk,
            )
            result_by_code = {row["item"].code: row for row in result["items"]}
            self.assertEqual(set(result_by_code), {code for code, _, _ in item_specs})

            for item_code, expected_weight, expected_target in item_specs:
                with self.subTest(cargo=cargo_code, item=item_code, calculation=True):
                    row = result_by_code[item_code]
                    self.assertEqual(row["peso"], Decimal(str(expected_weight)))
                    self.assertEqual(row["meta"], Decimal(str(expected_target)).quantize(Decimal("0.01")))
                    if item_code == "MTX06":
                        logrado = Decimal("1") / Decimal("3")
                    else:
                        logrado = Decimal("2" if item_code in ITEMS_INTERNOS else "1")
                    self.assertEqual(Decimal(row["logrado"]), logrado)
                    razon = razon_logro(logrado, Decimal(str(expected_target)))
                    self.assertEqual(row["razon"], razon)
                    self.assertEqual(row["puntaje"], puntaje_item(razon, expected_weight))
