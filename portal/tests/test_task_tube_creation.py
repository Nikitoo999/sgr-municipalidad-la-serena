from datetime import timedelta
from io import StringIO

from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from operaciones.models import Task, TubeEntry, TubeStatusChange
from sgr_core.models import InstitutionalGoal, Period

from .helpers import TEST_STORAGES, ensure_roles, make_delegation, make_employee, make_user


@override_settings(STORAGES=TEST_STORAGES)
class TaskTubeCreationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        today = timezone.localdate()
        cls.admin = make_user("task-admin", is_superuser=True, is_staff=True)
        cls.delegation = make_delegation("Centro", "DEL01")
        cls.other_delegation = make_delegation("Las Compañías", "DEL02")
        cls.roles = ensure_roles()
        cls.employee = make_employee(
            "task-employee", "10.000.201-8", cls.delegation, cls.roles["ROL04"],
            first_name="Valentina", last_name="Soto",
        )
        cls.delegate = make_employee(
            "task-delegate", "10.000.202-6", cls.delegation, cls.roles["ROL03"],
            first_name="Andrés", last_name="Muñoz",
        )
        cls.current = Period.objects.create(
            name="Período actual", start_date=today - timedelta(days=1), end_date=today, quarter=1,
        )
        cls.future = Period.objects.create(
            name="Período siguiente", start_date=today + timedelta(days=1),
            end_date=today + timedelta(days=30), quarter=2,
        )
        cls.goal = InstitutionalGoal.objects.create(
            name="Mantención barrial", period=cls.future, delegation=cls.delegation,
        )

    def test_admin_creation_appears_in_the_goal_period_and_delegation_immediately(self):
        self.client.force_login(self.admin)
        response = self.client.post(
            reverse("admin:operaciones_task_add"),
            {"goal": self.goal.pk, "title": "Reparar luminarias", "description": "Pasaje norte",
             "due_date": self.future.end_date.isoformat(), "status": "Pendiente", "_save": "Guardar",
             "activities-TOTAL_FORMS": "0", "activities-INITIAL_FORMS": "0"},
        )
        self.assertEqual(response.status_code, 302)
        task = Task.objects.get()
        entry = TubeEntry.objects.get(source_task=task)
        self.assertEqual(entry.delegation, self.delegation)
        self.assertEqual(entry.status, TubeEntry.Status.PENDING)
        self.assertEqual(entry.channel, TubeEntry.Channel.DELEGATION)
        self.assertEqual(entry.due_date, task.due_date)
        self.assertEqual(entry.history.get(kind=TubeStatusChange.Kind.CREATED).changed_by, self.admin)
        card_title = f"<h3>{entry.title}</h3>"
        self.assertNotContains(self.client.get(reverse("tubes")), card_title, html=True)

        self.client.post(reverse("switch_period"), {"period": self.future.pk})
        self.assertContains(self.client.get(reverse("tubes"), {"delegacion": self.delegation.pk}), card_title, html=True)
        self.assertNotContains(self.client.get(reverse("tubes"), {"delegacion": self.other_delegation.pk}), card_title, html=True)

    def test_delegado_crea_y_asigna_compromiso_desde_la_agenda(self):
        self.client.force_login(self.delegate.user)

        response = self.client.post(reverse("task_create"), {
            "title": "Reparar luminarias de la plaza",
            "description": "Revisar los equipos y coordinar su reposición.",
            "goal": self.goal.pk,
            "due_date": self.future.end_date.isoformat(),
            "assigned_to": self.employee.pk,
        }, follow=True)

        self.assertEqual(response.status_code, 200)
        task = Task.objects.get(title="Reparar luminarias de la plaza")
        entry = TubeEntry.objects.get(source_task=task)
        self.assertEqual(task.assigned_to, self.employee)
        self.assertEqual(entry.delegation, self.delegation)
        self.assertEqual(entry.responsible, self.employee)
        self.assertEqual(entry.status, TubeEntry.Status.PENDING)
        self.assertEqual(
            entry.history.get(kind=TubeStatusChange.Kind.CREATED).changed_by,
            self.delegate.user,
        )
        self.assertContains(response, task.code)

    def test_creacion_rechaza_meta_y_responsable_de_otra_delegacion(self):
        other_goal = InstitutionalGoal.objects.create(
            name="Meta norte", period=self.future, delegation=self.other_delegation,
        )
        other_employee = make_employee(
            "task-employee-north", "10.000.203-4", self.other_delegation, self.roles["ROL04"],
        )
        self.client.force_login(self.delegate.user)

        response = self.client.post(reverse("task_create"), {
            "title": "Asignación fuera de alcance",
            "goal": other_goal.pk,
            "due_date": self.future.end_date.isoformat(),
            "assigned_to": other_employee.pk,
        }, follow=True)

        self.assertEqual(response.status_code, 200)
        self.assertFalse(Task.objects.filter(title="Asignación fuera de alcance").exists())
        self.assertContains(response, "No se pudo crear el compromiso")

    def test_coordinador_sin_permiso_de_creacion_recibe_403(self):
        coordinator = make_employee(
            "task-coordinator", "10.000.204-2", self.delegation, self.roles["ROL02"],
        )
        coordinator.authorized_delegations.add(self.delegation)
        self.client.force_login(coordinator.user)

        response = self.client.post(reverse("task_create"), {
            "title": "No autorizado",
            "goal": self.goal.pk,
            "due_date": self.future.end_date.isoformat(),
            "assigned_to": self.employee.pk,
        })

        self.assertEqual(response.status_code, 403)
        self.assertFalse(Task.objects.filter(title="No autorizado").exists())

    def test_modal_preserva_datos_si_hay_error_y_cierra_al_crear(self):
        self.client.force_login(self.delegate.user)
        agenda = self.client.get(reverse("tasks"))
        self.assertContains(agenda, "+ Nuevo compromiso")
        self.assertNotContains(agenda, 'id="id_title"')
        url = reverse("task_create") + "?modal=1"
        response = self.client.get(url)
        self.assertEqual(response.headers["X-Frame-Options"], "SAMEORIGIN")
        self.assertContains(response, "Cancelar")
        fields = {
            "title": "Revisión de luminarias",
            "description": "Confirmar estado en terreno.",
            "goal": self.goal.pk,
            "assigned_to": self.employee.pk,
            "due_date": self.current.end_date.isoformat(),
        }
        invalid = self.client.post(url, fields)
        self.assertContains(invalid, 'data-has-errors="1"')
        self.assertContains(invalid, "El plazo debe estar dentro del período de la meta")
        for field, value in fields.items():
            self.assertEqual(str(invalid.context["form"][field].value()), str(value))
        self.assertFalse(Task.objects.exists())
        fields["due_date"] = self.future.end_date.isoformat()
        success = self.client.post(url, fields)
        self.assertTemplateUsed(success, "portal/modal_done.html")
        self.assertTrue(TubeEntry.alive.filter(source_task__title=fields["title"]).exists())

    def test_funcionario_no_ve_el_boton_ni_abre_el_modal(self):
        self.client.force_login(self.employee.user)
        self.assertNotContains(self.client.get(reverse("tasks")), "+ Nuevo compromiso")
        self.assertEqual(self.client.get(reverse("task_create") + "?modal=1").status_code, 403)

    def test_manual_migration_links_existing_card_without_duplicates(self):
        task = Task.objects.create(goal=self.goal, title="Limpiar plaza", due_date=self.future.end_date)
        entry = TubeEntry.objects.create(
            delegation=self.delegation, title=task.title, requester="Sistema",
            request_date=self.current.end_date, due_date=task.due_date,
            notes=f"Tarea migrada del Kanban (ID {task.pk}).",
        )
        for _ in range(2):
            call_command("migrar_tareas_a_tubos", stdout=StringIO())
        self.assertEqual(TubeEntry.objects.get(source_task=task), entry)
        self.assertEqual(TubeEntry.objects.count(), 1)
