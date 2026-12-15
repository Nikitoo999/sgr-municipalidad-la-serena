"""
Carga datos ficticios de demostración para el SGR (modelos actualizados).

Uso:
    python manage.py seed_demo

Es idempotente: se puede ejecutar varias veces sin duplicar registros.
Todos los funcionarios, RUT, correos y URLs de evidencia son FICTICIOS
(la guía del proyecto prohíbe cargar datos reales de funcionarios o
ciudadanos). Las delegaciones y sus descripciones corresponden a
información pública de la Municipalidad de La Serena.
"""
from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from io import StringIO

from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from operaciones.models import (
    Activity, Attention, Benefit, Employee, Evidence,
    Neighbor, Task, TaskReassignment, TubeEntry,
)
from sgr_core.models import (
    Achievement, AttentionSubtype, AttentionType, Delegation,
    InstitutionalGoal, MeasurementItem, Period, Position, ProjectItem,
    Role, RolePermission,
)
from sgr_core.roles import ensure_base_roles

DEMO_PASSWORD = "Demo2026!"
ADMIN_USER = "admin_demo"
LIMITED_USER = "limitado_demo"
BOSS_USER = "jefatura_centro"

# (nombre, descripción, color, código)
DELEGATIONS = [
    ("Avenida del Mar", "Borde costero, turismo, residencial y servicios", "#1D6FA5", "DEL02"),
    ("Centro", "Centro histórico, administrativo, comercial y patrimonial", "#C62828", "DEL01"),
    ("La Antena-La Florida", "Sector urbano oriental y barrios asociados", "#2E7D32", "DEL03"),
    ("Las Compañías", "Sector urbano norte de alta densidad y fuerte identidad territorial", "#6A1B9A", "DEL04"),
    ("La Pampa", "Sector urbano sur y áreas residenciales asociadas", "#E65100", "DEL05"),
    ("Rural", "Localidades y comunidades rurales dispersas", "#00796B", "DEL06"),
]

# (username, first_name, last_name, rut, delegacion, rol_code)
EMPLOYEES = [
    ("diego.molina", "Diego", "Molina Pinto", "10.000.004-4", "Centro", "ROL04"),
    ("elena.campas", "Elena", "Campas Mora", "10.000.005-5", "Centro", "ROL04"),
    ("gabriela.rojas", "Gabriela", "Rojas Lagos", "10.000.007-7", "Avenida del Mar", "ROL04"),
    ("hugo.pizarro", "Hugo", "Pizarro Reyes", "10.000.008-8", "Avenida del Mar", "ROL04"),
]

# delegacion -> [(nombre_meta, ponderacion, [(item, unidad, objetivo)])]
GOALS = {
    "Centro": [
        ("Atención territorial y operativos", "60.00", [
            ("Operativos en terreno realizados", "operativos", "12.00"),
            ("Solicitudes vecinales atendidas", "solicitudes", "40.00"),
        ]),
        ("Gestión del espacio público", "40.00", [
            ("Reportes de deterioro gestionados", "reportes", "20.00"),
        ]),
    ],
    "Avenida del Mar": [
        ("Coordinación estacional y espacios públicos", "60.00", [
            ("Reuniones con comercio y residentes", "reuniones", "8.00"),
            ("Inspecciones de espacios públicos", "inspecciones", "15.00"),
        ]),
        ("Seguridad y prevención", "40.00", [
            ("Actividades preventivas realizadas", "actividades", "10.00"),
        ]),
    ],
}

# (username_empleado, titulo, estado, dias_al_plazo, nombre_meta, descripcion)
TASKS = [
    ("diego.molina", "Operativo de limpieza calle Cienfuegos", "Completada", -10,
    "Atención territorial y operativos", "Coordinar retiro de escombros."),
    ("diego.molina", "Visita a junta vecinal Centro Histórico", "En Progreso", 5,
    "Atención territorial y operativos", "Levantar requerimientos de alumbrado."),
    ("elena.campas", "Reporte de deterioro en plaza", "Completada", -3,
    "Gestión del espacio público", "Informar a Obras Municipales."),
    ("elena.campas", "Reunión con comerciantes del casco antiguo", "Pendiente", 12,
    "Atención territorial y operativos", "Agendar reunión de coordinación."),
    ("gabriela.rojas", "Reunión con residentes de edificios costeros", "Completada", -7,
    "Coordinación estacional y espacios públicos", "Recoger opinión sobre temporada estival."),
    ("gabriela.rojas", "Inspección de accesos a playa", "En Progreso", 4,
    "Coordinación estacional y espacios públicos", "Revisar señalética y baños públicos."),
    ("hugo.pizarro", "Charla de prevención en borde costero", "Completada", -15,
    "Seguridad y prevención", "Coordinar con Seguridad Ciudadana."),
    # Tarea visible para limitado_demo (usuario de Centro): se asigna a elena
    # aquí y se reasigna a su Employee propio más abajo, cuando ya existe.
    ("elena.campas", "Catastro de luminarias apagadas en Centro", "Pendiente", 7,
    "Gestión del espacio público", "Registrar postes sin luz para derivar a Obras."),
]

# (titulo_tarea, nombre_actividad, dias_ejecucion_relativos)
ACTIVITIES = [
    ("Operativo de limpieza calle Cienfuegos", "Retiro de escombros y limpieza de vereda", -10),
    ("Visita a junta vecinal Centro Histórico", "Reunión con dirigentes vecinales", -1),
    ("Reporte de deterioro en plaza", "Inspección y registro fotográfico del daño", -3),
    ("Reunión con residentes de edificios costeros", "Encuesta de percepción vecinal", -7),
    ("Inspección de accesos a playa", "Revisión de señalética existente", -1),
    ("Charla de prevención en borde costero", "Charla informativa a comerciantes", -15),
    ("Catastro de luminarias apagadas en Centro", "Relevamiento de postes sin iluminación", -1),
]

# (nombre_actividad, url_imagen, validado)
EVIDENCES = [
    ("Retiro de escombros y limpieza de vereda", "https://ejemplo.cl/evidencias/ev-0001.jpg", True),
    ("Inspección y registro fotográfico del daño", "https://ejemplo.cl/evidencias/ev-0002.jpg", False),
    ("Reunión con dirigentes vecinales", "https://ejemplo.cl/evidencias/ev-0003.jpg", False),
    ("Encuesta de percepción vecinal", "https://ejemplo.cl/evidencias/ev-0004.jpg", True),
    ("Revisión de señalética existente", "https://ejemplo.cl/evidencias/ev-0005.jpg", False),
    ("Charla informativa a comerciantes", "https://ejemplo.cl/evidencias/ev-0006.jpg", False),
    ("Relevamiento de postes sin iluminación", "https://ejemplo.cl/evidencias/ev-0007.jpg", False),
]

# (titulo_tarea, username_origen, username_destino, motivo, dias_atras, notas)
REASSIGNMENTS = [
    ("Operativo de limpieza calle Cienfuegos", "diego.molina", "elena.campas", "vacation", 8,
    "La funcionaria asume el operativo durante las vacaciones del titular."),
    ("Reunión con comerciantes del casco antiguo", "elena.campas", "diego.molina", "absence", 3,
    "Derivación por licencia médica del titular."),
    ("Inspección de accesos a playa", "gabriela.rojas", "hugo.pizarro", "other", 2,
    "Apoyo del equipo en la inspección de señalética."),
]

# (username, tipo_beneficio, dias_atras, entregado)
BENEFITS = [
    ("diego.molina", "food_basket", 5, True),
    ("elena.campas", "school_kit", 3, False),
    ("gabriela.rojas", "medical_aid", 1, True),
]


# --- Catálogos de la Parte 2B (idempotentes) ---
# Códigos con el formato del Bloque 2A (DEL01, ROL01, TAT01: 2 dígitos;
# ITM001, SAT001: 3 dígitos). La migración sgr_core.0008 ya rellenó con ceros
# los códigos antiguos (ITM01 -> ITM001), así una base existente no duplica.
# (code, name, description, status)
PROJECT_ITEMS = [
    ("ITM001", "Operativos en terreno", "Operativos municipales realizados en las delegaciones.", "Activo"),
    ("ITM002", "Solicitudes vecinales", "Solicitudes de vecinos atendidas por la delegación.", "Activo"),
    ("ITM003", "Reportes de deterioro", "Reportes de deterioro del espacio público gestionados.", "Activo"),
    ("ITM004", "Reuniones comunitarias", "Reuniones con comercio, residentes y organizaciones.", "Activo"),
    ("ITM005", "Inspecciones preventivas", "Inspecciones de espacios públicos y seguridad.", "Activo"),
    ("ITM006", "Actividades preventivas", "Actividades de prevención y seguridad realizadas.", "Activo"),
    ("ITM007", "Certificados emitidos", "Certificados y documentos entregados a vecinos.", "Activo"),
]

# (code, name, description, status)
ATTENTION_TYPES = [
    ("TAT01", "Social", "Apoyo social, ayudas y beneficios.", "Activo"),
    ("TAT02", "Territorial", "Intervenciones en terreno y espacio público.", "Activo"),
    ("TAT03", "Administrativa", "Trámites, certificados y patentes.", "Activo"),
    ("TAT04", "Orientación ciudadana", "Orientación y consultas generales.", "Activo"),
    ("TAT05", "Emergencias", "Atención de emergencias (catálogo en revisión).", "Inactivo"),
]

# (code, name, type_code, status)
ATTENTION_SUBTYPES = [
    ("SAT001", "Ayuda social", "TAT01", "Activo"),
    ("SAT002", "Subsidio y beneficios", "TAT01", "Activo"),
    ("SAT003", "Visita a terreno", "TAT02", "Activo"),
    ("SAT004", "Reparación de luminaria", "TAT02", "Activo"),
    ("SAT005", "Certificado de residencia", "TAT03", "Activo"),
    ("SAT006", "Patente comercial", "TAT03", "Activo"),
    ("SAT007", "Orientación de trámites", "TAT04", "Activo"),
    ("SAT008", "Consulta general", "TAT04", "Inactivo"),
]

# RUT demo con dígito verificador válido (Bloque 2B: el ingreso de atención
# valida el RUT). Versiones anteriores del seed usaban 5 RUT con DV inválido:
# se corrigen en el lugar para no duplicar vecinos en una base existente.
NEIGHBOR_RUT_FIXES = {
    "10.101.010-1": "10.101.010-4",
    "12.121.212-2": "12.121.212-9",
    "13.131.313-3": "13.131.313-6",
    "14.141.414-4": "14.141.414-3",
    "15.151.515-5": "15.151.515-0",
}

# Usuarios demo cuyo funcionario debe tener RUT válido (el ingreso de atención
# valida el RUT y detecta si el solicitante es funcionario: con DV inválido no
# se podía probar "funcionario atendido como civil" con los usuarios demo).
DEMO_EMPLOYEE_USERNAMES = {
    "diego.molina", "elena.campas", "gabriela.rojas", "hugo.pizarro",
    LIMITED_USER, BOSS_USER, "coordinador", "coordinador2", "delegado",
    "funcionario", "delegado.mar", "funcionario.mar", "ignacio.vera",
    "camila.ortega", "valentina.soto",
}


def _rut_demo(rut):
    """RUT ficticio con su dígito verificador correcto (módulo 11)."""
    from portal.validators import format_rut, normalize_rut, rut_check_digit

    body, _ = normalize_rut(rut)
    return format_rut(body, rut_check_digit(body)) if body else rut


def _corregir_ruts_demo():
    """Corrige en el lugar el DV de los funcionarios demo de bases anteriores."""
    from django.db.models import Q

    demo = Employee.objects.filter(
        Q(user__username__in=DEMO_EMPLOYEE_USERNAMES) | Q(user__username__regex=r"^func[0-9]{3}$")
    )
    for emp in demo:
        nuevo = _rut_demo(emp.rut)
        if nuevo != emp.rut and not Employee.objects.filter(rut=nuevo).exclude(pk=emp.pk).exists():
            Employee.objects.filter(pk=emp.pk).update(rut=nuevo)


# (identifier, full_name, phone, email, status)
NEIGHBORS = [
    ("11.111.111-1", "María González Rojas", "+56911111111", "maria.gonzalez@ejemplo.cl", "Activo"),
    ("22.222.222-2", "Juan Pérez Soto", "+56922222222", "juan.perez@ejemplo.cl", "Activo"),
    ("33.333.333-3", "Ana Muñoz Contreras", "+56933333333", "ana.munoz@ejemplo.cl", "Activo"),
    ("44.444.444-4", "Pedro Álvarez Paredes", "+56944444444", "pedro.alvarez@ejemplo.cl", "Activo"),
    ("55.555.555-5", "Lucía Fernández Díaz", "+56955555555", "lucia.fernandez@ejemplo.cl", "Activo"),
    ("66.666.666-6", "Carlos Ramírez Vega", "+56966666666", "carlos.ramirez@ejemplo.cl", "Activo"),
    ("77.777.777-7", "Sofía Torres Aguilar", "+56977777777", "sofia.torres@ejemplo.cl", "Activo"),
    ("88.888.888-8", "Diego Hernández Mora", "+56988888888", "diego.hernandez@ejemplo.cl", "Activo"),
    ("99.999.999-9", "Elena Rivera Campos", "+56999999999", "elena.rivera@ejemplo.cl", "Activo"),
    ("10.101.010-4", "Miguel Soto Navarro", "+56910101010", "miguel.soto@ejemplo.cl", "Activo"),
    ("12.121.212-9", "Carmen Díaz Fuentes", "+56912121212", "carmen.diaz@ejemplo.cl", "Activo"),
    ("13.131.313-6", "Jorge Paredes León", "+56913131313", "jorge.paredes@ejemplo.cl", "Activo"),
    ("14.141.414-3", "Rosa Aguilar Cárdenas", "+56914141414", "rosa.aguilar@ejemplo.cl", "Activo"),
    ("15.151.515-0", "Luis Navarro Salas", "+56915151515", "luis.navarro@ejemplo.cl", "Activo"),
]

# Atenciones demo (clave natural estable: vecino + subtipo + delegación +
# descripción única). El número (ATN-0001, ...) lo genera el modelo.
# (neighbor_id, subtype_code, delegation_name, responsible_username, description, status)
ATTENTIONS = [
    ("11.111.111-1", "SAT001", "Centro", "funcionario", "Solicitud de ayuda social para grupo familiar.", "received"),
    ("22.222.222-2", "SAT003", "Centro", "funcionario", "Visita a terreno por denuncia de microbasural.", "in_progress"),
    ("33.333.333-3", "SAT005", "Centro", "funcionario", "Emisión de certificado de residencia.", "resolved"),
    ("44.444.444-4", "SAT002", "Avenida del Mar", "funcionario.mar", "Postulación a subsidio y beneficios sociales.", "received"),
    ("55.555.555-5", "SAT004", "Avenida del Mar", "funcionario.mar", "Reparación de luminaria en mal estado.", "in_progress"),
    ("66.666.666-6", "SAT003", "La Antena-La Florida", "funcionario", "Visita a terreno por sede vecinal.", "received"),
    ("77.777.777-7", "SAT001", "La Antena-La Florida", "funcionario", "Ayuda social por emergencia familiar.", "in_progress"),
    ("88.888.888-8", "SAT006", "Las Compañías", "coordinador2", "Solicitud de patente comercial.", "received"),
    ("99.999.999-9", "SAT007", "Las Compañías", "coordinador2", "Orientación de trámites municipales.", "resolved"),
    ("10.101.010-4", "SAT002", "La Pampa", "coordinador2", "Consulta por subsidio y beneficios.", "received"),
    ("12.121.212-9", "SAT005", "La Pampa", "coordinador2", "Certificado de residencia para postulación.", "in_progress"),
    ("13.131.313-6", "SAT003", "Rural", "coordinador2", "Visita a terreno en localidad rural.", "received"),
    ("14.141.414-3", "SAT007", "Rural", "coordinador2", "Orientación de trámites para comité rural.", "in_progress"),
    ("15.151.515-0", "SAT004", "Centro", "coordinador", "Reparación de luminaria en plaza central.", "received"),
]


#: Cargo de los usuarios demo con nombre propio (username -> código de cargo).
DEMO_POSITIONS = {
    "funcionario": "CAR02",        # Gestor Social (Centro)
    "funcionario.mar": "CAR03",    # Apoyo Administrativo (Avenida del Mar)
    "valentina.soto": "CAR02",
    "limitado_demo": "CAR02",
    "diego.molina": "CAR04",       # Organizaciones Comunitarias
    "elena.campas": "CAR06",       # Gestión y Planificación
    "gabriela.rojas": "CAR07",     # Coordinador de Servicios Comunitarios
    "hugo.pizarro": "CAR02",
    "ignacio.vera": "CAR03",
}
#: Cargos evaluados con metas cargadas, para repartir entre los funcionarios masivos.
ROTACION_CARGOS = ("CAR02", "CAR03", "CAR04", "CAR06", "CAR07")


#: Ítem sugerido por sub atención (catálogo demo SAT y catálogo real SUB).
SUBTYPE_ITEMS = {
    "SAT001": "MTX01", "SAT002": "MTX04", "SAT003": "MTX02", "SAT004": "MTX20",
    "SAT005": "MTX07", "SAT006": "MTX07", "SAT007": "MTX07", "SAT008": "MTX07",
    "SUB01": "MTX03", "SUB02": "MTX03", "SUB03": "MTX03",
    "SUB04": "MTX01", "SUB05": "MTX01", "SUB06": "MTX01", "SUB07": "MTX01", "SUB08": "MTX01",
    "SUB09": "MTX01", "SUB10": "MTX01", "SUB11": "MTX05", "SUB12": "MTX01", "SUB13": "MTX01",
}

#: Organización y directiva de demostración (datos ficticios del preview).
DEMO_ORG = "JJ.VV. VILLA EL FARO (DEMO)"
DEMO_DIRECTIVA = (
    ("Presidente/a", "Patricia Soto Molina", "14.552.890-3", "+56984123310"),
    ("Secretario/a", "Rodrigo Vera Díaz", "", "+56977654321"),
    ("Tesorero/a", "Javiera Muñoz Pérez", "", ""),
)


def _suggest_subtype_items():
    """Ítem sugerido para cada sub atención conocida (sin pisar lo configurado)."""
    items = {i.code: i for i in ProjectItem.objects.filter(code__in=set(SUBTYPE_ITEMS.values()))}
    for sub in AttentionSubtype.objects.filter(code__in=SUBTYPE_ITEMS, item__isnull=True):
        item = items.get(SUBTYPE_ITEMS[sub.code])
        if item is not None:
            sub.item = item
            sub.save(update_fields=["item", "updated_at"])


def _seed_demo_directiva(delegacion):
    """Organización ficticia con su organigrama, para probar "Directivo"."""
    from sgr_core.models import CommunityOrganization, DirectiveRole, OrganizationMember

    org, _ = CommunityOrganization.objects.get_or_create(
        name=DEMO_ORG,
        defaults={"category": "neighborhood", "delegation": delegacion, "territory": "DEMO",
                  "verified": True, "notes": "Organización ficticia de demostración."},
    )
    for rol_nombre, nombre, rut, telefono in DEMO_DIRECTIVA:
        rol = DirectiveRole.objects.filter(name=rol_nombre).first()
        if rol is None:
            continue
        if not OrganizationMember.objects.filter(organization=org, role=rol, deleted_at__isnull=True).exists():
            OrganizationMember.objects.create(organization=org, role=rol, full_name=nombre, rut=rut, phone=telefono)


# Solicitudes ficticias del tubo: (título, delegación, responsable, estado,
# días hacia atrás desde hoy (negativo = días desde el inicio del trimestre
# anterior), días de plazo, solicitante, teléfono, canal, apoyo).
DEMO_TUBOS = [
    ("Poda de árbol que tapa luminaria (DEMO)", "Centro", "diego.molina", "received", 3, 20,
     "Vecina Demo Uno", "+56 9 1111 0001", "delegation", ""),
    ("Retiro de escombros en pasaje (DEMO)", "Centro", "elena.campas", "received", 5, 15,
     "Vecino Demo Dos", "", "delegation", "Aseo y Ornato"),
    ("Reparación de luminaria apagada (DEMO)", "Centro", "diego.molina", "pending", 12, 7,
     "Vecina Demo Tres", "+56 9 1111 0003", "office", "Alumbrado público"),
    ("Demarcación de paso peatonal (DEMO)", "Avenida del Mar", "gabriela.rojas", "pending", 4, 30,
     "Vecino Demo Cuatro", "+56 9 1111 0004", "delegation", "Tránsito"),
    ("Limpieza de microbasural (DEMO)", "Centro", "elena.campas", "in_progress", 2, 25,
     "Vecina Demo Cinco", "+56 9 1111 0005", "delegation", "Aseo y Ornato"),
    ("Instalación de basurero en plaza (DEMO)", "Centro", "diego.molina", "done", 0, 10,
     "Vecino Demo Seis", "+56 9 1111 0006", "delegation", ""),
    # Trimestre anterior, aún abiertas: el cierre de trimestre las traspasa con prioridad.
    ("Bacheo de calzada (DEMO, trimestre anterior)", "Centro", "elena.campas", "pending", -65, 20,
     "Vecina Demo Siete", "+56 9 1111 0007", "delegation", "SECPLAN"),
    ("Mantención de juegos infantiles (DEMO, trimestre anterior)", "Avenida del Mar", "gabriela.rojas",
     "in_progress", -75, 10, "Vecino Demo Ocho", "+56 9 1111 0008", "office", "Infraestructura"),
]


def _seed_demo_tubos(delegs, hoy):
    """Solicitudes ficticias en las 4 columnas del tablero (idempotente)."""
    from sgr_core.models import CommunityOrganization
    from operaciones.models import TubeEntry, TubeStatusChange
    from operaciones.periodos import fechas_trimestre

    inicio, _, _ = fechas_trimestre(hoy)
    inicio_anterior, _, _ = fechas_trimestre(inicio - timedelta(days=1))
    org = CommunityOrganization.objects.filter(name=DEMO_ORG).first()
    for (titulo, deleg, resp, estado, offset, plazo, solicitante, telefono,
         canal, apoyo) in DEMO_TUBOS:
        if TubeEntry.objects.filter(title=titulo).exists():
            continue
        if offset >= 0:  # trimestre en curso: hace ``offset`` días
            fecha = max(hoy - timedelta(days=offset), inicio)
        else:  # trimestre anterior, todavía abierta
            fecha = inicio_anterior + timedelta(days=-offset)
        responsable = Employee.objects.filter(user__username=resp).first()
        entrada = TubeEntry.objects.create(
            delegation=delegs[deleg], channel=canal, title=titulo, requester=solicitante,
            contact_phone=telefono, responsible=responsable, request_date=fecha,
            due_date=fecha + timedelta(days=plazo), support_area=apoyo, status=estado,
            territory="DEMO", organization=org if deleg == "Centro" and estado == "pending" else None,
            notes="Solicitud ficticia de demostración.",
            completed_at=timezone.now() if estado == "done" else None,
        )
        TubeStatusChange.objects.create(
            entry=entrada, kind=TubeStatusChange.Kind.CREATED, to_value=entrada.get_status_display(),
            notes="Ingreso de demostración.",
        )


def _seed_movil_task(employee, delegation, goal, hoy):
    """Crea el compromiso de tarea usado por la PWA móvil de demostración."""
    from operaciones.models import TubeEntry, TubeStatusChange

    task, _ = Task.objects.update_or_create(
        title="Seguimiento móvil de evidencia (DEMO)",
        goal=goal,
        defaults={
            "description": "Actividad de demostración para subir evidencia desde la PWA.",
            "due_date": goal.period.start_date + timedelta(days=15),
            "status": "Pendiente",
            "assigned_to": employee,
        },
    )
    Activity.objects.get_or_create(
        task=task,
        name="Registro fotográfico móvil",
        defaults={"execution_date": hoy},
    )

    entry, created = TubeEntry.objects.get_or_create(
        title="Seguimiento móvil de evidencia (DEMO)",
        defaults={
            "delegation": delegation,
            "requester": "Sistema",
            "responsible": employee,
            "request_date": hoy,
            "due_date": hoy + timedelta(days=3),
            "status": TubeEntry.Status.PENDING,
            "source_task": task,
            "notes": "Compromiso de tarea para validar la PWA móvil.",
        },
    )
    if not created:
        changes = []
        for field, value in (
            ("delegation", delegation),
            ("responsible", employee),
            ("source_task", task),
        ):
            if getattr(entry, field + "_id") != value.pk:
                setattr(entry, field, value)
                changes.append(field)
        if changes:
            entry.save(update_fields=changes + ["updated_at"])
    else:
        TubeStatusChange.objects.create(
            entry=entry,
            kind=TubeStatusChange.Kind.CREATED,
            to_value=entry.get_status_display(),
            notes="Ingreso desde la demostración móvil.",
        )


def _seed_compromiso_fase3(employee, delegation, hoy):
    """Prepara un compromiso ficticio para demostrar el flujo web y móvil."""
    from operaciones.tareas_tubos import guardar_tarea_en_tubo

    periodo = Period.objects.filter(
        status="En curso",
        start_date__lte=hoy,
        end_date__gte=hoy,
        deleted_at__isnull=True,
    ).order_by("-start_date", "-pk").first()
    if periodo is None:
        trimestre = (hoy.month - 1) // 3 + 1
        primer_mes = (trimestre - 1) * 3 + 1
        inicio = date(hoy.year, primer_mes, 1)
        termino = (
            date(hoy.year, 12, 31) if primer_mes == 10
            else date(hoy.year, primer_mes + 3, 1) - timedelta(days=1)
        )
        periodo, _ = Period.objects.get_or_create(
            name=f"DEMO T{trimestre} {hoy.year} Centro",
            defaults={
                "start_date": inicio,
                "end_date": termino,
                "quarter": trimestre,
                "status": "En curso",
                "activated_at": timezone.now(),
            },
        )
    if periodo.status != "En curso" or periodo.start_date > hoy or periodo.end_date < hoy:
        trimestre = (hoy.month - 1) // 3 + 1
        primer_mes = (trimestre - 1) * 3 + 1
        periodo.start_date = date(hoy.year, primer_mes, 1)
        periodo.end_date = (
            date(hoy.year, 12, 31) if primer_mes == 10
            else date(hoy.year, primer_mes + 3, 1) - timedelta(days=1)
        )
        periodo.quarter = trimestre
        periodo.status = "En curso"
        periodo.activated_at = timezone.now()
        periodo.save(update_fields=[
            "start_date", "end_date", "quarter", "status", "activated_at", "updated_at",
        ])

    meta, _ = InstitutionalGoal.objects.get_or_create(
        name="Espacios públicos iluminados y seguros",
        period=periodo,
        delegation=delegation,
        defaults={
            "description": "Mejorar la iluminación y seguridad de plazas del sector.",
            "weight": "100.00",
        },
    )
    titulo = "Mejoramiento de luminarias en la plaza del sector Centro"
    vence = min(periodo.end_date, hoy + timedelta(days=5))
    tarea, creada = Task.objects.get_or_create(
        title=titulo,
        goal=meta,
        defaults={
            "description": "Inspeccionar los equipos y coordinar su reposición.",
            "due_date": vence,
            "status": "Pendiente",
            "assigned_to": employee,
        },
    )
    if not creada and tarea.assigned_to_id != employee.pk:
        tarea.assigned_to = employee
        tarea.save(update_fields=["assigned_to", "updated_at"])

    item = ProjectItem.objects.filter(code="MTX02", deleted_at__isnull=True).first()
    actividad, _ = Activity.objects.get_or_create(
        task=tarea,
        name="Inspección de luminarias y registro del trabajo",
        defaults={
            "execution_date": hoy,
            "item": item,
            "contact_name": "Directiva vecinal de demostración",
            "contact_phone": "+56 9 1111 2222",
        },
    )
    if actividad.item_id is None and item is not None:
        actividad.item = item
        actividad.save(update_fields=["item", "updated_at"])

    guardar_tarea_en_tubo(tarea)
    entrada = TubeEntry.objects.get(source_task=tarea)
    return periodo, meta, tarea, actividad, entrada


def _assign_demo_positions():
    """Asigna cargo a los funcionarios demo que aún no lo tienen (idempotente).

    Los delegados quedan como CAR01 (Delegado). Los coordinadores no se miden en
    la matriz. Nunca se reemplaza un cargo ya asignado (p. ej. a mano).
    """
    cargos = {p.code: p for p in Position.objects.filter(code__startswith="CAR")}
    if not cargos:
        return
    sin_cargo = (
        Employee.objects.filter(deleted_at__isnull=True, position__isnull=True)
        .select_related("user", "role").order_by("pk")
    )
    rotacion = [cargos[c] for c in ROTACION_CARGOS if c in cargos]
    for i, emp in enumerate(sin_cargo):
        codigo = DEMO_POSITIONS.get(emp.user.username)
        if codigo is None and emp.role.scope == "own_delegation":
            codigo = "CAR01"
        if codigo is not None:
            cargo = cargos.get(codigo)
        elif emp.role.scope == "own_records" and rotacion:
            cargo = rotacion[i % len(rotacion)]
        else:
            cargo = None
        if cargo is not None:
            emp.position = cargo
            emp.save(update_fields=["position", "updated_at"])


def _seed_massive(delegs, subtypes, goals, hoy):
    """Volumen masivo idempotente: 2.000+ registros y 50+ por CRUD transaccional.

    Genera vecinos, atenciones, tareas, actividades y evidencias con claves
    naturales deterministas (``get_or_create``), de modo que ejecutar el comando
    varias veces nunca duplica registros.
    """
    User = get_user_model()
    deleg_list = list(delegs.values())
    rol04 = Role.objects.filter(code="ROL04").first()

    # --- Empleados masivos (50, rol Funcionario) ---
    if rol04 is not None:
        for i in range(1, 51):
            username = f"func{i:03d}"
            u, _created = User.objects.get_or_create(
                username=username,
                defaults={
                    "first_name": f"Funcionario {i:03d}", "last_name": "Demo",
                    "email": f"{username}@ejemplo.cl",
                },
            )
            if _created:
                u.set_password(DEMO_PASSWORD)
                u.save()
            Employee.objects.get_or_create(
                user=u,
                defaults={
                    "rut": _rut_demo(f"20.000.{i:03d}-5"),
                    "delegation": deleg_list[i % len(deleg_list)],
                    "role": rol04,
                },
            )

    responsables = list(User.objects.filter(
        is_active=True, employee__isnull=False,
    ).order_by("id"))
    if not responsables:
        responsables = list(User.objects.filter(is_superuser=True)[:1])
    subtype_list = (
        [s for s in subtypes.values() if s.status == "Activo"] or list(subtypes.values())
    )
    goal_list = list(goals.values())

    # --- Vecinos masivos (200) ---
    total_vecinos = 200
    for i in range(1, total_vecinos + 1):
        identifier = f"NBR-{i:05d}"
        Neighbor.objects.get_or_create(
            identifier=identifier,
            defaults={
                "full_name": f"Vecino masivo {i:04d}",
                "phone": f"+569{i:08d}",
                "email": f"vecino{i:04d}@ejemplo.cl",
                "status": "Activo",
            },
        )
    bulk_neighbors = {
        n.identifier: n
        for n in Neighbor.objects.filter(identifier__startswith="NBR-")
    }

    # --- Atenciones masivas (1.800) ---
    statuses = ("received", "in_progress", "resolved")
    for i in range(1, 1801):
        neighbor = bulk_neighbors[f"NBR-{(i % total_vecinos) + 1:05d}"]
        subtype = subtype_list[i % len(subtype_list)]
        deleg = deleg_list[i % len(deleg_list)]
        resp = responsables[i % len(responsables)]
        Attention.objects.get_or_create(
            neighbor=neighbor,
            attention_subtype=subtype,
            delegation=deleg,
            description=f"Registro masivo de atención #{i:05d} - {subtype.name}.",
            defaults={
                "attention_type": subtype.attention_type,
                "responsible": resp,
                "status": statuses[i % len(statuses)],
            },
        )

    # --- Tareas masivas (60) ---
    for i in range(1, 61):
        goal = goal_list[i % len(goal_list)]
        due = goal.period.start_date + timedelta(days=(i % 20) + 5)
        Task.objects.get_or_create(
            title=f"Tarea masiva #{i:04d}",
            goal=goal,
            defaults={
                "description": f"Tarea creada por seed_demo (volumen masivo #{i:04d}).",
                "due_date": due,
                "status": "Pendiente",
            },
        )

    # --- Actividades masivas (60, una por tarea masiva) ---
    tasks_masivos = list(
        Task.objects.filter(title__startswith="Tarea masiva").order_by("id")
    )
    for i, task in enumerate(tasks_masivos, start=1):
        Activity.objects.get_or_create(
            task=task,
            name=f"Actividad masiva #{i:04d}",
            defaults={"execution_date": hoy - timedelta(days=(i % 30))},
        )

    # --- Evidencias masivas (60, una por actividad masiva) ---
    actividades_masivas = list(
        Activity.objects.filter(name__startswith="Actividad masiva").order_by("id")
    )
    for i, activity in enumerate(actividades_masivas):
        Evidence.objects.get_or_create(
            activity=activity,
            defaults={
                "image_url": f"https://ejemplo.cl/evidencias/masiva-{i:05d}.jpg",
                "is_validated": (i % 2 == 0),
            },
        )


class Command(BaseCommand):
    help = "Carga datos ficticios de demostración sobre los modelos actuales (idempotente)."

    @transaction.atomic
    def handle(self, *args, **options):
        hoy = timezone.localdate()
        User = get_user_model()

        # --- Roles base (idempotente) ---
        roles = {role.code: role for role in ensure_base_roles(Role, RolePermission)}

        # Normaliza el nombre legado (también lo hace la migración de datos).
        if not Delegation.objects.filter(name="La Antena-La Florida").exists():
            Delegation.objects.filter(name="La Antena").update(name="La Antena-La Florida")

        # --- Delegaciones (asegura código, color y descripción) ---
        delegs = {}
        for nombre, desc, color, code in DELEGATIONS:
            d, creado = Delegation.objects.get_or_create(
                name=nombre, defaults={"description": desc, "color": color, "code": code},
            )
            if not creado:
                campos = {
                    campo: valor
                    for campo, valor in (
                        ("description", desc),
                        ("color", color),
                        ("code", code),
                    )
                    if getattr(d, campo) != valor
                }
                if campos:
                    for campo, valor in campos.items():
                        setattr(d, campo, valor)
                    d.save(update_fields=list(campos))
            delegs[nombre] = d

        # --- Usuarios + Funcionarios (Employee) ---
        empleados = {}
        for username, first, last, rut, deleg, rol in EMPLOYEES:
            u, creado = User.objects.get_or_create(
                username=username,
                defaults={"first_name": first, "last_name": last, "email": f"{username}@ejemplo.cl", "is_staff": True},
            )
            if creado:
                u.set_password(DEMO_PASSWORD)
                u.save()
            emp, _ = Employee.objects.get_or_create(
                user=u, defaults={"rut": _rut_demo(rut), "delegation": delegs[deleg], "role": roles[rol]},
            )
            if emp.role_id != roles[rol].pk:
                emp.role = roles[rol]
                emp.save(update_fields=["role"])
            empleados[username] = emp

        # --- Períodos ---
        periodo, _ = Period.objects.get_or_create(
            name="Trimestre Jul-Sep 2026",
            defaults={"start_date": date(2026, 7, 1), "end_date": date(2026, 9, 30),
                    "quarter": 3, "status": "En curso"},
        )
        Period.objects.get_or_create(
            name="Trimestre Abr-Jun 2026",
            defaults={"start_date": date(2026, 4, 1), "end_date": date(2026, 6, 30),
                    "quarter": 2, "status": "Cerrado"},
        )

        # --- Metas institucionales + ítems + cumplimiento ---
        goals = {}
        for deleg, lista in GOALS.items():
            for nombre_meta, pond, items in lista:
                goal, _ = InstitutionalGoal.objects.get_or_create(
                    name=nombre_meta, period=periodo, delegation=delegs[deleg],
                    defaults={"description": f"Meta de {deleg}", "weight": pond},
                )
                goals[nombre_meta] = goal
                Achievement.objects.get_or_create(goal=goal, defaults={"percentage": "45.00"})
                for it_nombre, unidad, objetivo in items:
                    MeasurementItem.objects.get_or_create(
                        goal=goal, name=it_nombre,
                        defaults={"unit_of_measure": unidad, "baseline": "0.00", "target_value": objetivo},
                    )

        # --- Tareas (Task) ---
        tasks = {}
        for username, titulo, estado, dias, meta, desc in TASKS:
            goal = goals[meta]
            plazo = hoy + timedelta(days=dias)
            # el plazo debe caer dentro del período de la meta (lo exige el clean() de TaskForm)
            if not (goal.period.start_date <= plazo <= goal.period.end_date):
                plazo = goal.period.start_date + timedelta(days=15)
            t, _ = Task.objects.get_or_create(
                title=titulo, goal=goal,
                defaults={"description": desc, "due_date": plazo, "status": estado},
            )
            resp = empleados[username]
            if t.assigned_to_id != resp.id:
                t.assigned_to = resp
                t.save(update_fields=["assigned_to"])
            tasks[titulo] = t

        # --- Actividades (Activity) ---
        activities = {}
        for titulo_tarea, nombre_act, dias in ACTIVITIES:
            a, _ = Activity.objects.get_or_create(
                task=tasks[titulo_tarea], name=nombre_act,
                defaults={"execution_date": hoy + timedelta(days=dias)},
            )
            activities[nombre_act] = a

        # --- Evidencias (Evidence) ---
        for nombre_act, url, validado in EVIDENCES:
            Evidence.objects.get_or_create(
                activity=activities[nombre_act],
                defaults={"image_url": url, "is_validated": validado},
            )

        # --- Derivaciones de tareas (TaskReassignment) ---
        # Repartidas entre 2 delegaciones (Centro y Avenida del Mar) para poder
        # comprobar el scoping por delegación en el admin.
        for titulo, origen, destino, motivo, dias, notas in REASSIGNMENTS:
            TaskReassignment.objects.get_or_create(
                task=tasks[titulo],
                original_employee=empleados[origen],
                reassigned_employee=empleados[destino],
                defaults={
                    "reason": motivo,
                    "reassigned_at": timezone.now() - timedelta(days=dias),
                    "notes": notas,
                },
            )

        # --- Beneficios (Benefit) ---
        # delivery_area debe coincidir con la delegación del funcionario (lo valida clean())
        for username, tipo, dias, entregado in BENEFITS:
            emp = empleados[username]
            Benefit.objects.get_or_create(
                employee=emp, benefit_type=tipo,
                defaults={
                    "delivery_area": emp.delegation,
                    "delivered_at": (timezone.now() - timedelta(days=dias)) if entregado else None,
                    "delivered": entregado,
                },
            )

        # --- Usuarios del Django Admin (administrador y limitado) ---
        admin_u, _ = User.objects.get_or_create(
            username=ADMIN_USER, defaults={"email": f"{ADMIN_USER}@ejemplo.cl"},
        )
        admin_u.is_staff = admin_u.is_superuser = True
        admin_u.set_password(DEMO_PASSWORD)
        admin_u.save()

        lim_u, _ = User.objects.get_or_create(
            username=LIMITED_USER,
            defaults={"first_name": "Usuario", "last_name": "Limitado", "email": f"{LIMITED_USER}@ejemplo.cl"},
        )
        lim_u.is_staff, lim_u.is_superuser = True, False
        lim_u.set_password(DEMO_PASSWORD)
        lim_u.save()
        # el usuario limitado también necesita su propio Employee, para que
        # TaskAdmin.get_queryset() pueda filtrar por su delegación (scoping)
        lim_emp, _ = Employee.objects.get_or_create(
            user=lim_u, defaults={"rut": _rut_demo("10.000.099-9"), "delegation": delegs["Centro"], "role": roles["ROL04"]},
        )
        if lim_emp.role_id != roles["ROL04"].pk:
            lim_emp.role = roles["ROL04"]
            lim_emp.save(update_fields=["role"])
        permisos = Permission.objects.filter(
            content_type__app_label="operaciones",
            codename__in=["view_task", "change_task", "view_activity", "view_evidence", "change_evidence"],
        )
        lim_u.user_permissions.set(permisos)
        # Tarea propia del usuario limitado: se reasigna a su Employee para
        # poder probar el scoping de Usuario (assigned_to propio).
        t_lim = tasks.get("Catastro de luminarias apagadas en Centro")
        if t_lim is not None and t_lim.assigned_to_id != lim_emp.id:
            t_lim.assigned_to = lim_emp
            t_lim.save(update_fields=["assigned_to"])

        # --- Jefatura de delegación (Centro): ve todo lo de su delegación ---
        boss_u, _ = User.objects.get_or_create(
            username=BOSS_USER,
            defaults={"first_name": "Jefatura", "last_name": "Centro", "email": f"{BOSS_USER}@ejemplo.cl", "is_staff": True},
        )
        boss_u.is_staff = True
        boss_u.is_superuser = False
        boss_u.set_password(DEMO_PASSWORD)
        boss_u.save()
        boss_emp, _ = Employee.objects.get_or_create(
            user=boss_u, defaults={"rut": _rut_demo("10.000.100-2"), "delegation": delegs["Centro"], "role": roles["ROL03"]},
        )
        if boss_emp.role_id != roles["ROL03"].pk or boss_emp.delegation_id != delegs["Centro"].id:
            boss_emp.role, boss_emp.delegation = roles["ROL03"], delegs["Centro"]
            boss_emp.save(update_fields=["role", "delegation"])
        boss_u.user_permissions.set(permisos)

        # --- Usuarios demo de acceso (correo + clave Demo2026!) ---
        def demo_user(username, first_name, last_name, *, superuser=False, active=True):
            email = f"{username}@example.test"
            user, _ = User.objects.get_or_create(
                username=username,
                defaults={"first_name": first_name, "last_name": last_name, "email": email},
            )
            user.email = email
            if superuser:
                user.is_staff = True
                user.is_superuser = True
            user.is_active = active
            user.set_password(DEMO_PASSWORD)
            user.save()
            return user

        def demo_employee(user, rut, delegacion, rol_code, autorizadas=()):
            emp, creado = Employee.objects.get_or_create(
                user=user,
                defaults={"rut": _rut_demo(rut), "delegation": delegs[delegacion], "role": roles[rol_code]},
            )
            if not creado:
                cambios = []
                if emp.delegation_id != delegs[delegacion].pk:
                    emp.delegation = delegs[delegacion]
                    cambios.append("delegation")
                if emp.role_id != roles[rol_code].pk:
                    emp.role = roles[rol_code]
                    cambios.append("role")
                if cambios:
                    emp.save(update_fields=cambios)
            esperadas = {delegs[nombre].pk for nombre in autorizadas}
            actuales = set(emp.authorized_delegations.values_list("pk", flat=True))
            if actuales != esperadas:
                emp.authorized_delegations.set(esperadas)
            return emp

        # Superadministrador: SIN Employee (rol virtual por ser superusuario).
        demo_user("superadmin", "Super", "Administrador", superuser=True)

        # Coordinador de DEL01-DEL03 y coordinador de DEL04-DEL06.
        demo_employee(
            demo_user("coordinador", "Coordinadora", "Zona 1"),
            "10.000.110-1", "Centro", "ROL02",
            autorizadas=("Centro", "Avenida del Mar", "La Antena-La Florida"),
        )
        demo_employee(
            demo_user("coordinador2", "Coordinadora", "Zona 2"),
            "10.000.111-9", "Las Compañías", "ROL02",
            autorizadas=("Las Compañías", "La Pampa", "Rural"),
        )

        # Delegado y funcionario en DEL01 (Centro).
        demo_employee(demo_user("delegado", "Delegada", "Centro"), "10.000.112-7", "Centro", "ROL03")
        funcionario = demo_employee(
            demo_user("funcionario", "Funcionaria", "Centro"),
            "10.000.113-5", "Centro", "ROL04",
        )
        _seed_movil_task(
            funcionario,
            delegs["Centro"],
            goals["Atención territorial y operativos"],
            hoy,
        )
        demo_employee(
            demo_user("camila.ortega", "Camila", "Ortega Rivas"),
            "10.000.120-8", "Centro", "ROL02", autorizadas=("Centro",),
        )
        funcionaria_flujo = demo_employee(
            demo_user("valentina.soto", "Valentina", "Soto Araya"),
            "10.000.121-6", "Centro", "ROL04",
        )

        # Al menos un delegado y un funcionario en DEL02 (Avenida del Mar).
        demo_employee(
            demo_user("delegado.mar", "Delegada", "Avenida del Mar"), "10.000.114-3", "Avenida del Mar", "ROL03",
        )
        demo_employee(
            demo_user("funcionario.mar", "Funcionaria", "Avenida del Mar"), "10.000.115-1", "Avenida del Mar", "ROL04",
        )

        # Funcionario de DEL03 (La Antena-La Florida), usuario inactivo.
        demo_employee(
            demo_user("ignacio.vera", "Ignacio", "Vera", active=False),
            "10.000.116-6", "La Antena-La Florida", "ROL04",
        )

        # --- Catálogos de la Parte 2B (idempotentes) ---
        for code, name, description, status in PROJECT_ITEMS:
            ProjectItem.objects.update_or_create(
                code=code,
                defaults={"name": name, "description": description, "status": status},
            )
        for code, name, description, status in ATTENTION_TYPES:
            AttentionType.objects.update_or_create(
                code=code,
                defaults={"name": name, "description": description, "status": status},
            )
        types = {t.code: t for t in AttentionType.objects.all()}
        subtypes = {}
        for code, name, type_code, status in ATTENTION_SUBTYPES:
            subtype, _ = AttentionSubtype.objects.update_or_create(
                code=code,
                defaults={
                    "name": name, "attention_type": types[type_code],
                    "status": status,
                },
            )
            subtypes[code] = subtype
        for old_rut, new_rut in NEIGHBOR_RUT_FIXES.items():
            if not Neighbor.objects.filter(identifier=new_rut).exists():
                Neighbor.objects.filter(identifier=old_rut).update(identifier=new_rut)
        for identifier, full_name, phone, email, status in NEIGHBORS:
            Neighbor.objects.update_or_create(
                identifier=identifier,
                defaults={
                    "full_name": full_name, "phone": phone,
                    "email": email, "status": status,
                },
            )

        # --- Atenciones demo (clave natural estable, sin duplicar) ---
        # Clave natural: (vecino, subtipo, delegación, descripción única).
        # El número (ATN-0001, ...) lo genera el modelo en save().
        # created_at se reparte en los últimos 10 días (solo al crear, para
        # que una segunda corrida no mueva las fechas).
        base_now = timezone.now()
        for i, (neighbor_id, subtype_code, deleg_name, resp_username, description, status) in enumerate(ATTENTIONS):
            subtype = subtypes[subtype_code]
            attention, created = Attention.objects.get_or_create(
                neighbor=Neighbor.objects.get(identifier=neighbor_id),
                attention_subtype=subtype,
                delegation=delegs[deleg_name],
                description=description,
                defaults={
                    "attention_type": subtype.attention_type,
                    "responsible": User.objects.get(username=resp_username),
                    "status": status,
                    # Bloque 2B: las visitas a terreno quedan marcadas.
                    "requires_visit": subtype_code == "SAT003",
                },
            )
            if created:
                created_at = base_now - timedelta(days=(i % 10), hours=i)
                Attention.objects.filter(pk=attention.pk).update(created_at=created_at)

        # --- Volumen masivo (objetivo pauta: 2.000+ registros y 50+ por CRUD) ---
        _seed_massive(delegs, subtypes, goals, hoy)

        # --- Cargos, metas por cargo y cargo de cada funcionario demo ---
        # Sin cargo, un funcionario no tiene ítems ni metas: Cumplimiento, el
        # semáforo y el ranking quedaban vacíos en la base de demostración.
        call_command("seed_cargos", stdout=StringIO())
        call_command("seed_metas_cargos", stdout=StringIO())
        _assign_demo_positions()
        _suggest_subtype_items()
        demo_period, demo_goal, demo_task, demo_activity, demo_entry = _seed_compromiso_fase3(
            funcionaria_flujo, delegs["Centro"], hoy,
        )
        _seed_demo_directiva(delegs["Centro"])
        _seed_demo_tubos(delegs, hoy)
        _corregir_ruts_demo()

        self.stdout.write(self.style.SUCCESS("Datos de demostración cargados."))
        self.stdout.write(f"  Administrador:  {ADMIN_USER} / {DEMO_PASSWORD}")
        self.stdout.write(f"  Usuario limitado (delegación Centro): {LIMITED_USER} / {DEMO_PASSWORD}")
        self.stdout.write(f"  Jefatura (delegación Centro): {BOSS_USER} / {DEMO_PASSWORD}")
        self.stdout.write(f"  Coordinadora demostración: camila.ortega@example.test / {DEMO_PASSWORD}")
        self.stdout.write(f"  Funcionaria demostración: valentina.soto@example.test / {DEMO_PASSWORD}")
        self.stdout.write(
            f"  Compromiso Fase 3: {demo_entry.code} · {demo_task.title} "
            f"({demo_period.name}; meta {demo_goal.name}; actividad {demo_activity.code})"
        )
        self.stdout.write("  Usuarios demo de acceso (example.test):")
        for demo in (
            "superadmin", "coordinador", "coordinador2", "delegado", "delegado.mar",
            "funcionario", "funcionario.mar", "ignacio.vera", "camila.ortega", "valentina.soto",
        ):
            self.stdout.write(f"    {demo}@example.test / {DEMO_PASSWORD}")