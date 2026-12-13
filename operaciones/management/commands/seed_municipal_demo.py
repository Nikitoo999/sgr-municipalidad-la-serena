"""Carga reproducible de datos municipales ficticios para demostración local."""

from datetime import date, timedelta
from io import BytesIO

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone
from PIL import Image, ImageDraw

from operaciones.models import (
    Activity,
    Attention,
    Employee,
    EmployeeFeedback,
    Evidence,
    EmployeeGoalAssignment,
    Neighbor,
    ReviewStatus,
    Task,
    TubeEntry,
)
from operaciones.tareas_tubos import derivar_atencion_en_tubo, guardar_tarea_en_tubo
from sgr_core.models import (
    AttentionSubtype,
    AttentionType,
    CommunityOrganization,
    Delegation,
    InstitutionalGoal,
    Period,
    Position,
    PositionItemGoal,
    ProjectItem,
    Role,
    RolePermission,
)
from sgr_core.roles import ensure_base_roles


DEMO_PASSWORD = "Demo2026!"
TRIMESTRE_MESES = (
    "Ene-Mar",
    "Abr-Jun",
    "Jul-Sep",
    "Oct-Dic",
)
FIRST_NAMES = (
    "Valeria", "Andres", "Camila", "Matias", "Fernanda", "Sebastian",
    "Constanza", "Diego", "Antonia", "Felipe", "Josefa", "Nicolas",
    "Catalina", "Vicente", "Martina", "Benjamin", "Isidora", "Lucas",
)
LAST_NAMES = (
    "Araya", "Soto", "Rivas", "Paredes", "Molina", "Vera",
    "Contreras", "Muñoz", "Rivera", "Diaz", "Fuentes", "Gonzalez",
)


def synthetic_image(name, label, size=(480, 270)):
    buffer = BytesIO()
    image = Image.new("RGB", size, "#e7ece9")
    draw = ImageDraw.Draw(image)
    draw.rectangle((12, 12, size[0] - 12, size[1] - 12), outline="#6b1f1f", width=3)
    draw.text((30, 110), f"SIMULACION DEMO - {label}", fill="#163d35")
    image.save(buffer, format="PNG")
    return SimpleUploadedFile(name, buffer.getvalue(), "image/png")


class Command(BaseCommand):
    help = "Carga datos municipales ficticios controlados para una base de demostración aislada."

    @transaction.atomic
    def handle(self, *args, **options):
        today = timezone.localdate()
        ensure_base_roles(Role, RolePermission)
        quarter = (today.month - 1) // 3 + 1
        previous_index = 1 if quarter > 1 else 4
        previous_year = today.year if quarter > 1 else today.year - 1
        previous_month = (previous_index - 1) * 3 + 1
        previous_start = date(previous_year, previous_month, 1)
        previous_end = date(previous_year, previous_month + 2, 1)
        previous_end = (previous_end + timedelta(days=31)).replace(day=1) - timedelta(days=1)

        current_start = date(today.year, (quarter - 1) * 3 + 1, 1)
        current_end = date(today.year, current_start.month + 2, 1)
        current_end = (current_end + timedelta(days=31)).replace(day=1) - timedelta(days=1)

        next_index = quarter + 1 if quarter < 4 else 1
        next_year = today.year if quarter < 4 else today.year + 1
        next_month = (next_index - 1) * 3 + 1
        next_start = date(next_year, next_month, 1)
        next_end = date(next_year, next_month + 2, 1)
        next_end = (next_end + timedelta(days=31)).replace(day=1) - timedelta(days=1)

        delegation_specs = (
            ("Avenida del Mar", "DEL02"),
            ("Centro", "DEL01"),
            ("La Antena-La Florida", "DEL03"),
            ("Las Compañías", "DEL04"),
            ("La Pampa", "DEL05"),
            ("Rural", "DEL06"),
        )
        for name, code in delegation_specs:
            Delegation.objects.get_or_create(
                name=name,
                defaults={"code": code, "status": "Activa"},
            )
        delegations = list(
            Delegation.objects.filter(
                deleted_at__isnull=True,
                status="Activa",
                name__in=[name for name, _code in delegation_specs],
            ).order_by("code")[:6]
        )

        periods = []
        specs = (
            (f"Trimestre {TRIMESTRE_MESES[previous_index - 1]} {previous_year}", previous_start, previous_end, previous_index, "Cerrado"),
            (f"Trimestre {TRIMESTRE_MESES[quarter - 1]} {today.year}", current_start, current_end, quarter, "En curso"),
            (f"Trimestre {TRIMESTRE_MESES[next_index - 1]} {next_year}", next_start, next_end, next_index, "En curso"),
        )
        for name, start, end, q, status in specs:
            period, _ = Period.objects.get_or_create(
                name=name,
                defaults={
                    "start_date": start,
                    "end_date": end,
                    "quarter": q,
                    "status": status,
                },
            )
            periods.append(period)

        call_command("seed_cargos", stdout=self.stdout)
        call_command("seed_metas_cargos", stdout=self.stdout)

        User = get_user_model()
        superuser, super_created = User.objects.get_or_create(
            username="superadmin_demo",
            defaults={
                "first_name": "Administradora",
                "last_name": "Municipal Demo",
                "email": "superadmin.demo@example.test",
                "is_staff": True,
                "is_superuser": True,
                "is_active": True,
            },
        )
        if super_created:
            superuser.set_password(DEMO_PASSWORD)
            superuser.save(update_fields=["password"])
        elif not superuser.is_superuser or not superuser.is_active:
            superuser.is_superuser = True
            superuser.is_staff = True
            superuser.is_active = True
            superuser.save(update_fields=["is_superuser", "is_staff", "is_active"])
        roles = {role.code: role for role in Role.objects.filter(deleted_at__isnull=True)}
        positions = {position.code: position for position in Position.objects.filter(deleted_at__isnull=True)}
        for i in range(35):
            delegation = delegations[i % 6]
            if i < 6:
                role = roles.get("ROL02")
            elif i < 12:
                role = roles.get("ROL03")
            else:
                role = roles.get("ROL04")
            if role is None:
                continue
            username = f"municipal_demo_{i + 1:02d}"
            user, created = User.objects.get_or_create(
                username=username,
                defaults={
                    "first_name": FIRST_NAMES[i % len(FIRST_NAMES)],
                    "last_name": LAST_NAMES[(i * 3) % len(LAST_NAMES)],
                    "email": f"{username}@example.test",
                    "is_active": True,
                },
            )
            if created:
                user.set_password(DEMO_PASSWORD)
                user.save(update_fields=["password"])
            position_code = ("CAR02", "CAR03", "CAR04", "CAR06", "CAR07")[
                i % 5
            ]
            position = positions.get(position_code)
            if role.code == "ROL03":
                position = positions.get("CAR01") or position
            employee, _ = Employee.objects.get_or_create(
                user=user,
                defaults={
                    "rut": f"20.50.{100 + i:03d}-{i % 10}",
                    "delegation": delegation,
                    "role": role,
                    "position": position,
                },
            )
            if employee.delegation_id != delegation.pk:
                employee.delegation = delegation
            if employee.role_id != role.pk:
                employee.role = role
            if position is not None and employee.position_id != position.pk:
                employee.position = position
            employee.save(update_fields=["delegation", "role", "position", "updated_at"])
            if role.code == "ROL02":
                employee.authorized_delegations.set([delegation])

        employees = list(
            Employee.objects.filter(user__username__startswith="municipal_demo_", deleted_at__isnull=True)
            .select_related("user", "delegation", "position")
            .order_by("pk")
        )

        current_period = periods[1]
        for employee in employees:
            if employee.position_id is None:
                continue
            matrix = PositionItemGoal.objects.filter(
                position=employee.position,
                period=current_period,
            )
            for assignment in matrix:
                EmployeeGoalAssignment.objects.get_or_create(
                    period=current_period,
                    employee=employee,
                    item=assignment.item,
                    defaults={
                        "position": employee.position,
                        "delegation": employee.delegation,
                        "weight": assignment.weight,
                        "target_value": assignment.target_value,
                    },
                )

        for period in periods:
            for delegation in delegations:
                InstitutionalGoal.objects.get_or_create(
                    name=f"Gestión municipal DEMO {delegation.code} {period.name}",
                    period=period,
                    delegation=delegation,
                    defaults={"weight": "100.00", "description": "Meta sintética de demostración."},
                )

        types = list(AttentionType.objects.filter(deleted_at__isnull=True, status="Activo").order_by("pk"))
        subtypes = list(AttentionSubtype.objects.filter(deleted_at__isnull=True, status="Activo").select_related("attention_type").order_by("pk"))
        if not types:
            types = [
                AttentionType.objects.create(
                    code=f"DEM-T{index:02d}",
                    name=name,
                    description="Catálogo sintético de demostración.",
                    status="Activo",
                )
                for index, name in enumerate(("Social", "Territorial", "Administrativa"), start=1)
            ]
        if not subtypes:
            subtypes = [
                AttentionSubtype.objects.create(
                    code=f"DEM-S{index:02d}",
                    name=name,
                    attention_type=types[index % len(types)],
                    status="Activo",
                )
                for index, name in enumerate(("Atención vecinal", "Visita territorial", "Gestión administrativa"), start=1)
            ]
        if not types or not subtypes:
            raise RuntimeError("No se pudo preparar el catálogo sintético de atenciones.")

        neighbors = []
        for i in range(150):
            neighbor, _ = Neighbor.objects.get_or_create(
                identifier=f"NBR-DEMO-{i + 1:03d}",
                defaults={
                    "full_name": f"Vecino Ficticio {i + 1:03d}",
                    "phone": f"+569900{i:05d}",
                    "email": f"vecino.demo.{i + 1:03d}@example.test",
                    "status": "Activo",
                },
            )
            neighbors.append(neighbor)

        organizations = []
        category_specs = (
            ("neighborhood", "Junta Vecinal DEMO", 30),
            ("sports", "Club Deportivo DEMO", 10),
            ("senior", "Club Adulto Mayor DEMO", 10),
            ("other", "Organización Comunitaria DEMO", 10),
        )
        organization_index = 1
        for category, prefix, count in category_specs:
            for i in range(count):
                delegation = delegations[(organization_index - 1) % len(delegations)]
                org, _ = CommunityOrganization.objects.get_or_create(
                    name=f"{prefix} {i + 1:02d}",
                    defaults={
                        "category": category,
                        "delegation": delegation,
                        "territory": f"Sector ficticio {i + 1:02d}",
                        "verified": True,
                        "status": "Activo",
                        "notes": "Organización creada con datos de demostración.",
                    },
                )
                organizations.append(org)
                organization_index += 1

        attention_type_by_index = types
        created_attentions = []
        for i in range(250):
            neighbor = neighbors[i % len(neighbors)]
            delegation = delegations[i % len(delegations)]
            subtype = subtypes[i % len(subtypes)]
            employee = employees[i % len(employees)]
            status_values = (
                Attention.AttentionStatus.RECEIVED,
                Attention.AttentionStatus.IN_PROGRESS,
                Attention.AttentionStatus.RESOLVED,
            )
            attention, created = Attention.objects.get_or_create(
                neighbor=neighbor,
                attention_subtype=subtype,
                delegation=delegation,
                description=f"Atención municipal ficticia de demostración #{i + 1:03d}.",
                defaults={
                    "attention_type": subtype.attention_type,
                    "responsible": employee.user,
                    "status": status_values[i % len(status_values)],
                    "organization": organizations[i % len(organizations)] if i % 5 == 0 else None,
                    "intake_period": periods[i % 3],
                    "requires_visit": i % 4 == 0,
                },
            )
            if created:
                created_attentions.append(attention)
            elif attention.status in (
                Attention.AttentionStatus.RECEIVED,
                Attention.AttentionStatus.IN_PROGRESS,
            ):
                created_attentions.append(attention)

        for i, attention in enumerate(created_attentions[:60]):
            if attention.status not in (
                Attention.AttentionStatus.RESOLVED,
                Attention.AttentionStatus.UNRESOLVED,
            ):
                derivar_atencion_en_tubo(attention)

        items = list(ProjectItem.objects.filter(deleted_at__isnull=True, status="Activo").order_by("pk"))
        goals = list(InstitutionalGoal.objects.filter(
            deleted_at__isnull=True,
            period=periods[1],
        ).select_related("delegation").order_by("pk"))
        if not goals:
            goals = list(InstitutionalGoal.objects.filter(deleted_at__isnull=True).select_related("delegation").order_by("pk"))
        if not goals:
            raise RuntimeError("No se pudo preparar una meta sintética.")

        task_count = 120
        tasks = []
        for i in range(task_count):
            period = periods[i % len(periods)]
            delegation = delegations[i % len(delegations)]
            goal = next((g for g in goals if g.delegation_id == delegation.pk), goals[i % len(goals)])
            employee = next((e for e in employees if e.delegation_id == delegation.pk), employees[i % len(employees)])
            due = max(period.start_date, min(period.end_date, today + timedelta(days=(i % 21) - 12)))
            status = ("Pendiente", "En Progreso", "Completada")[i % 3]
            task, _ = Task.objects.get_or_create(
                title=f"Compromiso municipal DEMO {i + 1:03d}",
                goal=goal,
                defaults={
                    "description": "Actividad territorial ficticia asignada para demostración.",
                    "due_date": due,
                    "status": status,
                    "assigned_to": employee,
                },
            )
            if task.assigned_to_id != employee.pk:
                task.assigned_to = employee
                task.save(update_fields=["assigned_to", "updated_at"])
            tasks.append(task)
            if i < 100:
                guardar_tarea_en_tubo(task)

        activities = []
        for i in range(150):
            task = tasks[i % task_count]
            activity, _ = Activity.objects.get_or_create(
                task=task,
                name=f"Actividad de demostración {i + 1:03d}",
                defaults={
                    "execution_date": today - timedelta(days=i % 30),
                    "item": items[i % len(items)] if items else None,
                },
            )
            activities.append(activity)

        coordinators = [
            employee for employee in employees
            if employee.role_id and employee.role.code == "ROL02"
        ]
        for i, activity in enumerate(activities):
            evidence, created = Evidence.objects.get_or_create(
                activity=activity,
                submitted_by=activity.task.assigned_to,
                defaults={
                    "is_validated": i % 5 < 2,
                },
            )
            if created:
                evidence.file = synthetic_image(
                    f"demostracion-{i + 1:03d}.png",
                    f"Evidencia municipal ficticia {i + 1:03d}",
                )
                evidence.save(update_fields=["file", "updated_at"])
                if i % 5 in (0, 1):
                    evidence.review_status = ReviewStatus.APPROVED
                    evidence.is_validated = True
                    evidence.validated_by = (
                        coordinators[i % len(coordinators)].user
                        if coordinators
                        else None
                    )
                    evidence.validated_at = timezone.now()
                elif i % 5 == 2:
                    evidence.review_status = ReviewStatus.REJECTED
                    evidence.is_validated = False
                    evidence.review_notes = "Material ficticio rechazado para probar la corrección."
                else:
                    evidence.review_status = ReviewStatus.PENDING
                    evidence.is_validated = False
                evidence.save()
                if evidence.review_status == ReviewStatus.APPROVED:
                    activity.status = Activity.Status.DONE
                    activity.approved_period = activity.task.goal.period
                    activity.credited_employee = evidence.submitted_by
                    activity.approved_on = today
                    activity.save(update_fields=[
                        "status",
                        "approved_period",
                        "credited_employee",
                        "approved_on",
                        "updated_at",
                    ])

        letters = []
        for i in range(40):
            kind = "Reclamo" if i < 15 else "Felicitación"
            delegation = delegations[i % len(delegations)]
            employee = employees[i % len(employees)]
            letter, _ = TubeEntry.objects.get_or_create(
                title=f"{kind} municipal DEMO {i + 1:02d}",
                channel=TubeEntry.Channel.LETTERS,
                defaults={
                    "delegation": delegation,
                    "origin": TubeEntry.Origin.EXTERNAL,
                    "requester": f"Solicitante ficticio {i + 1:02d}",
                    "responsible": employee,
                    "request_date": today - timedelta(days=(i % 35)),
                    "due_date": today + timedelta(days=(i % 20) - 5),
                    "status": (
                        TubeEntry.Status.DONE if i % 7 == 0
                        else TubeEntry.Status.IN_PROGRESS if i % 3 == 0
                        else TubeEntry.Status.PENDING
                    ),
                    "letter_number": kind,
                    "notes": "Carta sintética de demostración.",
                    "intake_period": periods[i % len(periods)],
                },
            )
            letters.append(letter)

        for i in range(15):
            employee = employees[i % len(employees)]
            EmployeeFeedback.objects.get_or_create(
                employee=employee,
                kind=EmployeeFeedback.Kind.COMPLAINT,
                date=today - timedelta(days=i % 20),
                description=f"Reclamo sintético de demostración #{i + 1:02d}",
                defaults={"registered_by": coordinators[i % len(coordinators)].user if coordinators else None},
            )
        for i in range(25):
            employee = employees[(i + 5) % len(employees)]
            feedback, created = EmployeeFeedback.objects.get_or_create(
                employee=employee,
                kind=EmployeeFeedback.Kind.PRAISE,
                date=today - timedelta(days=i % 20),
                description=f"Felicitación sintética de demostración #{i + 1:02d}",
                defaults={"registered_by": coordinators[i % len(coordinators)].user if coordinators else None},
            )
            if created and not feedback.file:
                feedback.file = synthetic_image(
                    f"felicitacion-demo-{i + 1:02d}.png",
                    "Felicitación sintética",
                )
                feedback.save(update_fields=["file", "updated_at"])

        self.stdout.write(self.style.SUCCESS(
            "Datos municipales ficticios cargados: "
            "35 funcionarios, 150 vecinos, 60 organizaciones, 250 atenciones, "
            "120 tareas, 40 cartas y 150 evidencias sintéticas."
        ))
