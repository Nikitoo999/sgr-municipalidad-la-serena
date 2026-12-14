"""Carga reproducible de datos municipales ficticios para demostración local."""

from datetime import timedelta
from io import BytesIO
from pathlib import Path

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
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
    TubeStatusChange,
)
from operaciones.periodos import TUBO_ABIERTO, fechas_trimestre, nombre_trimestre
from operaciones.tareas_tubos import asignar_seguimiento_en_tubo, derivar_atencion_en_tubo, guardar_tarea_en_tubo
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
        database = str(connection.settings_dict["NAME"])
        in_memory = database == ":memory:" or (database.startswith("file:") and "mode=memory" in database)
        if connection.vendor != "sqlite" or not (in_memory or ".demo" in Path(database).parts):
            raise CommandError("Usa una base SQLite de demostración dentro de .demo.")
        today = timezone.localdate()
        ensure_base_roles(Role, RolePermission)
        current_start, current_end, _ = fechas_trimestre(today)
        days = (current_start - timedelta(days=1), today, current_end + timedelta(days=1))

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
        for day, status in zip(days, ("Cerrado", "En curso", "En curso")):
            start, end, q = fechas_trimestre(day)
            name = nombre_trimestre(start)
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
                employee.authorized_delegations.add(delegation, delegations[(i + 1) % len(delegations)])

        employees = list(
            Employee.objects.filter(user__username__startswith="municipal_demo_", deleted_at__isnull=True)
            .select_related("user", "delegation", "position")
            .order_by("pk")
        )

        staff_by_delegation = {
            delegation.pk: [employee for employee in employees
                            if employee.delegation_id == delegation.pk and employee.role.code == "ROL04"]
            for delegation in delegations
        }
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

        derivable_attentions = []
        for i in range(250):
            neighbor = neighbors[i % len(neighbors)]
            delegation = delegations[i % len(delegations)]
            subtype = subtypes[i % len(subtypes)]
            staff = staff_by_delegation[delegation.pk]
            batch = i // len(delegations)
            employee = staff[batch % len(staff)]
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
                    "status": status_values[(batch + i) % len(status_values)],
                    "organization": organizations[i % len(organizations)] if i % 5 == 0 else None,
                    "intake_period": periods[1 if batch % 5 else 0],
                    "requires_visit": i % 4 == 0,
                },
            )
            if (not created and attention.status in (Attention.AttentionStatus.RECEIVED, Attention.AttentionStatus.IN_PROGRESS)
                    and attention.intake_period_id == current_period.pk
                    and getattr(getattr(attention.responsible, "employee", None), "delegation_id", None) != delegation.pk):
                attention.responsible = employee.user
                attention.save(update_fields=["responsible", "updated_at"])
                TubeEntry.alive.filter(source_attention=attention, source_task__isnull=True).update(responsible=employee)
            if i < 60 and attention.status in (
                Attention.AttentionStatus.RECEIVED,
                Attention.AttentionStatus.IN_PROGRESS,
            ):
                derivable_attentions.append(attention)

        derived = []
        for attention in derivable_attentions:
            if attention.status not in (
                Attention.AttentionStatus.RESOLVED,
                Attention.AttentionStatus.UNRESOLVED,
            ):
                entry, _ = derivar_atencion_en_tubo(attention)
                derived.append(entry)

        # Casos de entrada y cierre por delegación, con el respaldo usado por el tubo.
        for delegation in delegations:
            samples = [entry for entry in derived if entry.delegation_id == delegation.pk
                       and entry.intake_period_id == current_period.pk]
            if len(samples) >= 2:
                received, done = samples[:2]
                if not received.history.exclude(kind="created").exists() and received.status != TubeEntry.Status.DONE:
                    received.status = TubeEntry.Status.RECEIVED
                    received.save(update_fields=["status", "updated_at"])
                if not done.history.exclude(kind="created").exists() and done.status != TubeEntry.Status.DONE:
                    done.proof_image = synthetic_image(f"cierre-{delegation.code}.png", f"Cierre en {delegation.name}")
                    done.status = TubeEntry.Status.DONE
                    done.completed_at = timezone.now()
                    done.save(update_fields=["proof_image", "status", "completed_at", "updated_at"])

        goals = {
            (goal.period_id, goal.delegation_id): goal
            for goal in InstitutionalGoal.alive.filter(name__startswith="Gestión municipal DEMO")
        }
        task_count = 120
        tasks = []
        for i in range(task_count):
            delegation = delegations[i % len(delegations)]
            batch = i // len(delegations)
            period = periods[0 if batch % 5 == 0 else 2 if batch % 5 >= 3 else 1]
            goal = goals[period.pk, delegation.pk]
            staff = staff_by_delegation[delegation.pk]
            employee = staff[batch % len(staff)]
            due = max(period.start_date, min(period.end_date, today + timedelta(days=(i % 21) - 12)))
            status = ("Pendiente", "En Progreso", "Completada")[batch % 3]
            if period == periods[0]:
                status = "Pendiente"
            task, created = Task.objects.get_or_create(
                title=f"Compromiso municipal DEMO {i + 1:03d}",
                defaults={
                    "goal": goal,
                    "description": "Actividad territorial ficticia asignada para demostración.",
                    "due_date": due,
                    "status": status,
                    "assigned_to": employee,
                },
            )
            # Corrige el seed anterior, que asignaba cada tarea al primer coordinador.
            if (not created and task.goal.period.status != "Cerrado"
                    and (not task.assigned_to_id or getattr(task.assigned_to.role, "code", None) == "ROL02")
                    and not task.reassignments.exists()):
                task.assigned_to = employee
                update = ["assigned_to", "updated_at"]
                if not task.activities.filter(evidences__is_validated=True).exists():
                    task.goal = goal
                    task.due_date = due
                    task.status = status
                    update += ["goal", "due_date", "status"]
                task.save(update_fields=update)
                TubeEntry.alive.filter(source_task=task).update(
                    responsible=employee, due_date=task.due_date,
                )
            # El seed anterior fijó la misma meta para tareas con plazo en enero.
            # Corrige la programación ficticia sin mover las aprobaciones ya contabilizadas.
            if (task.goal.period_id == current_period.pk and current_period.status != "Cerrado"
                    and task.due_date >= periods[2].start_date
                    and not task.reassignments.exists()
                    and not TubeEntry.alive.filter(source_task=task, carried_to_period__isnull=False).exists()):
                task.goal = goals[periods[2].pk, delegation.pk]
                task.save(update_fields=["goal", "updated_at"])
            if (period == periods[2] and task.goal.period_id == current_period.pk
                    and current_period.status != "Cerrado" and task.status != "Completada"
                    and not task.reassignments.exists()
                    and not task.activities.filter(evidences__is_validated=True).exists()
                    and not TubeStatusChange.objects.filter(entry__source_task=task).exclude(
                        kind=TubeStatusChange.Kind.CREATED,
                    ).exists()):
                task.goal = goal
                task.due_date = due
                task.save(update_fields=["goal", "due_date", "updated_at"])
                TubeEntry.alive.filter(source_task=task).update(due_date=due)
            tasks.append(task)
            guardar_tarea_en_tubo(task)

        position_items = {}
        for assignment in PositionItemGoal.objects.filter(period=current_period).select_related("item"):
            if assignment.item.code != "MTX06":
                position_items.setdefault(assignment.position_id, []).append(assignment.item)

        activities = []
        for i in range(150):
            task = tasks[i % task_count]
            items = position_items.get(task.assigned_to.position_id, [])
            item = items[(i // len(delegations)) % len(items)] if items else None
            activity, _ = Activity.objects.get_or_create(
                task=task,
                name=f"Actividad de demostración {i + 1:03d}",
                defaults={
                    "execution_date": today - timedelta(days=i % 30),
                    "item": item,
                    "contact_name": f"Vecino de prueba {i + 1:03d}",
                    "contact_phone": f"+569900{i:05d}",
                },
            )
            if (task.goal.period.status != "Cerrado" and activity.name.startswith("Actividad de demostración")
                    and activity.item_id not in {entry.pk for entry in items}):
                activity.item = item
                activity.contact_name = activity.contact_name or f"Vecino de prueba {i + 1:03d}"
                activity.contact_phone = activity.contact_phone or f"+569900{i:05d}"
                activity.save(update_fields=["item", "contact_name", "contact_phone", "updated_at"])
            activities.append(activity)

        coordinators = [
            employee for employee in employees
            if employee.role_id and employee.role.code == "ROL02"
        ]
        for i, activity in enumerate(activities):
            evidence = Evidence.alive.filter(activity=activity).order_by("pk").first()
            created = evidence is None
            if created:
                evidence = Evidence.objects.create(activity=activity, submitted_by=activity.task.assigned_to)
            elif (activity.task.goal.period.status != "Cerrado" and evidence.submitted_by_id
                  and getattr(evidence.submitted_by.role, "code", None) == "ROL02"):
                evidence.submitted_by = activity.task.assigned_to
                evidence.save(update_fields=["submitted_by", "updated_at"])
                if evidence.is_validated:
                    activity.credited_employee = evidence.submitted_by
                    activity.save(update_fields=["credited_employee", "updated_at"])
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
            staff = staff_by_delegation[delegation.pk]
            employee = staff[(i // len(delegations)) % len(staff)]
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
                    "intake_period": current_period,
                },
            )
            if letter.status != TubeEntry.Status.DONE and not letter.source_task_id:
                if not letter.responsible_id or letter.responsible.delegation_id != delegation.pk:
                    letter.responsible = employee
                if (letter.intake_period_id and letter.intake_period.start_date > letter.request_date
                        and current_period.start_date <= letter.request_date <= current_period.end_date):
                    letter.intake_period = current_period
                letter.save(update_fields=["responsible", "intake_period", "updated_at"])
            letters.append(letter)

        sample_tube = next((entry for entry in derived if entry.intake_period_id == current_period.pk
                            and entry.status in TUBO_ABIERTO and not entry.source_task_id), None)
        sample_letter = next((entry for entry in letters if entry.delegation_id == delegations[0].pk
                              and entry.intake_period.start_date <= current_period.end_date
                              and entry.status in TUBO_ABIERTO and not entry.source_task_id), None)
        for entry, title in (
            (sample_tube, "Confirmar solución territorial DEMO"),
            (sample_letter, "Confirmar entrega de respuesta DEMO"),
        ):
            if entry and not Task.objects.filter(title=title).exists():
                employee = staff_by_delegation[entry.delegation_id][0]
                task = asignar_seguimiento_en_tubo(entry, Task(
                    goal=goals[current_period.pk, entry.delegation_id], title=title, assigned_to=employee,
                    due_date=min(today + timedelta(days=2), current_period.end_date),
                    description="Confirmar la entrega y registrar el resultado de la gestión.",
                ), superuser)
                items = position_items.get(employee.position_id, [])
                Activity.objects.create(
                    task=task, name="Verificar resultado con el equipo", execution_date=today,
                    item=items[0] if items else None,
                )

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
            "120 compromisos base, seguimientos, 40 cartas y 150 evidencias sintéticas."
        ))
