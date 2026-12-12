"""Preparación de datos ficticios. Las comprobaciones se realizan en Edge."""

from datetime import timedelta

from django.utils import timezone

from operaciones.models import Activity, Attention, Evidence, Neighbor, Task
from portal.tests.helpers import ensure_roles, make_delegation, make_employee, make_user
from portal.validators import format_rut, rut_check_digit
from sgr_core.models import (
    AttentionSubtype, AttentionType, InstitutionalGoal, Period, Position, PositionItemGoal, ProjectItem,
)


PASSWORD = "EV4-local-Pruebas!71"
CONTACT_PHONE = "+56900000001"
ITEM = "Visitas de prueba"
ACTIVITY = "Visita EV4 QA"
GOAL = "Meta EV4 QA"
INDICATOR = "Visitas QA"
DESCRIPTION = "Solicitud ficticia de orientación EV4"
ROLE_NAME = "Rol de catálogo EV4"


def rut(number):
    body = str(99000000 + number)
    return format_rut(body, rut_check_digit(body))


class Scenario:
    def __init__(self):
        self.today = timezone.localdate()
        self.activity_date = self.today - timedelta(days=max(self.today.weekday() - 4, 0))
        self.roles = ensure_roles()
        self.north = make_delegation("QA Norte", "QANORTE", commune="Comuna ficticia EV4")
        self.south = make_delegation("QA Sur", "QASUR", commune="Comuna ficticia EV4")
        self.worker = self.employee("qa-funcionario", 1, "Funcionario QA", self.north, "ROL04")
        self.period = Period.objects.create(
            name="QA B", start_date=self.today - timedelta(days=14),
            end_date=self.today + timedelta(days=14), quarter=(self.today.month - 1) // 3 + 1,
        )

    def employee(self, username, number, name, delegation, role):
        return make_employee(
            username, rut(number), delegation, self.roles[role],
            first_name=name, password=PASSWORD,
        )

    def admin(self):
        return make_user(
            "qa-administrador", first_name="Administrador QA",
            password=PASSWORD, is_superuser=True, is_staff=True,
        )

    def attention_catalog(self):
        kind = AttentionType.objects.create(code="TAT01", name="Orientación QA")
        subtype = AttentionSubtype.objects.create(
            code="SAT01", name="Consulta ficticia", attention_type=kind,
        )
        return kind, subtype

    def territorial_attentions(self):
        kind, subtype = self.attention_catalog()
        records = []
        for i, delegation in enumerate((self.north, self.south), start=11):
            resident = Neighbor.objects.create(
                identifier=rut(i), full_name=f"Solicitante de {delegation.name}", phone=CONTACT_PHONE,
            )
            records.append(Attention.objects.create(
                neighbor=resident, delegation=delegation, attention_type=kind, attention_subtype=subtype,
                description=f"Atención ficticia de {delegation.name}", responsible=self.worker.user,
            ))
        return records

    def matrix(self):
        position = Position.objects.create(code="CAR99", name="Cargo evaluable QA")
        self.worker.position = position
        self.worker.save(update_fields=["position"])
        item = ProjectItem.objects.create(code="MTX01", name=ITEM, requires_contact=True)
        PositionItemGoal.objects.create(
            position=position, item=item, period=self.period, target_value=10, weight=100,
        )
        return position, item

    def task(self, period):
        goal = InstitutionalGoal.objects.create(name=f"Meta fuente {period.name}", period=period, delegation=self.north)
        return Task.objects.create(
            goal=goal, title=f"Tarea ficticia {period.name}", assigned_to=self.worker, due_date=period.end_date,
        )

    def period_results(self):
        position, item = self.matrix()
        earlier = Period.objects.create(
            name="QA A", start_date=self.today - timedelta(days=28),
            end_date=self.period.start_date - timedelta(days=1), quarter=self.period.quarter,
        )
        PositionItemGoal.objects.create(
            position=position, item=item, period=earlier, target_value=10, weight=100,
        )
        for period, count in ((earlier, 4), (self.period, 8)):
            task = self.task(period)
            for index in range(count):
                day = period.start_date + timedelta(days=1 + index // 4)
                activity = Activity.objects.create(
                    name=f"Visita ficticia {index + 1}", task=task, item=item, execution_date=day,
                    status=Activity.Status.DONE, contact_name="Contacto QA", contact_phone=CONTACT_PHONE,
                )
                Evidence.objects.create(activity=activity, is_validated=True, review_status="approved")
        return earlier


def synthetic_pdf(path):
    """Escribe un PDF válido y pequeño con una página y texto totalmente sintético."""
    stream = b"BT /F1 18 Tf 40 170 Td (Evidencia ficticia EV4) Tj ET"
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 320 220] /Contents 4 0 R "
        b"/Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    data = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for index, obj in enumerate(objects, start=1):
        offsets.append(len(data))
        data.extend(b"%d 0 obj\n" % index + obj + b"\nendobj\n")
    xref = len(data)
    data.extend(b"xref\n0 %d\n0000000000 65535 f \n" % len(offsets))
    for offset in offsets[1:]:
        data.extend(b"%010d 00000 n \n" % offset)
    data.extend(b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(offsets), xref))
    path.write_bytes(data)
