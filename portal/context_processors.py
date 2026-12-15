"""Contexto común del portal (Parte 3: template común e Inicio).

Expone en cada render: acceso resuelto una vez por request, delegaciones
permitidas/activa, colores ``--dc``/``--dm`` de la insignia y menú filtrado
por permiso ``view``. Réplica en Python ``readable``/``mixWhite`` de
"docs/diseno/sgr_interfaz_referencia (2).html".
"""
from django.contrib.messages import get_messages

from . import access
from .crud.config import registered_modules
from .period_context import active_period, available_periods
from .modules import MODULE_DESCRIPTIONS, MODULE_ICONS, MODULE_LABELS, MODULE_ORDER, MODULE_URL_NAMES

#: Color institucional (insignia "todas" y respaldo sin color de delegación).
INSTITUTIONAL_COLOR = "#920000"


def _hex_to_rgb(value):
    value = value.lstrip("#")
    return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))


def _rgb_to_hex(rgb):
    return "#{:02x}{:02x}{:02x}".format(*(max(0, min(255, round(v))) for v in rgb))


def _luminance(rgb):
    def channel(v):
        v /= 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4

    r, g, b = (channel(v) for v in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def readable(hex_color, steps=24):
    """Oscurece ×0,94 por paso hasta contraste 4,5:1 contra blanco."""
    rgb = list(_hex_to_rgb(hex_color))
    for _ in range(steps):
        if 1.05 / (_luminance(rgb) + 0.05) >= 4.5:
            break
        rgb = [v * 0.94 for v in rgb]
    return _rgb_to_hex(rgb)


def mix_white(hex_color, proportion=0.55):
    """Mezcla el color con blanco en la proporción indicada."""
    return _rgb_to_hex([v + (255 - v) * proportion for v in _hex_to_rgb(hex_color)])


def badge_colors(base_color):
    """Devuelve ``(--dc, --dm)`` para la insignia de delegación."""
    base = (base_color or "").strip() or INSTITUTIONAL_COLOR
    if not base.startswith("#") or len(base) != 7:
        base = INSTITUTIONAL_COLOR
    try:
        return readable(base), mix_white(base, 0.55)
    except (ValueError, TypeError):
        return INSTITUTIONAL_COLOR, mix_white(INSTITUTIONAL_COLOR, 0.55)


def _profile_context(user):
    """Datos del usuario (y su Employee) para el mini menú y el modal de perfil."""
    employee = getattr(user, "employee", None)
    if employee is not None:
        role_name = employee.role.name if employee.role else "—"
        scope_label = employee.role.scope_label if employee.role else "—"
        rut = employee.rut
        photo_url = employee.photo.url if employee.photo else ""
        phone = employee.phone or ""
        address = employee.address or ""
        base = employee.delegation
        base_delegation = f"{base.code} | Delegación {base.name}" if base else "—"
        authorized = [
            {"code": d.code, "name": d.name, "color": d.color or ""}
            for d in employee.authorized_delegations.all()
        ]
    else:
        role_name = "Superadministrador" if user.is_superuser else "—"
        scope_label = "Todas las delegaciones" if user.is_superuser else "—"
        rut = "—"
        photo_url = ""
        phone = ""
        address = ""
        base_delegation = "—"
        authorized = []
    return {
        "first_name": user.first_name or "",
        "last_name": user.last_name or "",
        "full_name": user.get_full_name() or user.username,
        "username": user.username,
        "email": user.email or "",
        "rut": rut,
        "phone": phone,
        "address": address,
        "role_name": role_name,
        "scope_label": scope_label,
        "base_delegation": base_delegation,
        "authorized_delegations": authorized,
        "photo_url": photo_url,
        "has_employee": employee is not None,
    }


def _badge_count(request):
    """Contador de la campana; nunca rompe la página si algo falla."""
    if request.GET.get("modal") == "1":
        return 0
    try:
        from .alerts import badge_count

        return badge_count(request)
    except Exception:  # pragma: no cover - la campana es informativa
        return 0


def sgr_context(request):
    """Variables comunes del shell (cabecera, menú, delegación activa)."""
    info = access.get_access(request)
    allowed = access.allowed_delegations(request.user)
    active = access.get_active_delegation(request)
    is_all = active == access.ALL_DELEGATIONS

    if is_all:
        active_code = "ALL"
        active_name = "Todas las delegaciones"
        base_color = INSTITUTIONAL_COLOR
    elif active is not None:
        active_code = active.code
        active_name = f"{active.code} | Delegación {active.name}"
        base_color = active.color or INSTITUTIONAL_COLOR
    else:
        active_code = ""
        active_name = ""
        base_color = INSTITUTIONAL_COLOR

    dc, dm = badge_colors(base_color)
    can_switch = len(allowed) > 1 or (info.role is not None and info.role.scope == "all")

    crud_keys = {module.module_key for module in registered_modules()}
    menu = [
        {
            "key": module,
            "maintenance": module in crud_keys,
            "label": MODULE_LABELS[module],
            "description": MODULE_DESCRIPTIONS[module],
            "icon": MODULE_ICONS[module],
            "url_name": MODULE_URL_NAMES[module],
        }
        for module in MODULE_ORDER
        if info.can(module, "view")
    ]

    if getattr(request.user, "is_authenticated", False):
        display_name = request.user.get_full_name() or request.user.username
    else:
        display_name = ""
    initials = "".join(w[0] for w in display_name.split()[:2]).upper()

    profile = {}
    if getattr(request.user, "is_authenticated", False):
        profile = _profile_context(request.user)

    # Mensajes serializados en el servidor: el template los inyecta con
    # ``json_script`` (JSON válido fuera del <script> de ejecución), así el
    # validador del editor no los marca como errores de JavaScript.
    storage = get_messages(request)
    flashed = [
        {"tags": message.tags, "text": str(message.message)}
        for message in storage
    ]

    goal_modules = ("goals", "positions", "items", "achievements", "reports", "periods")
    operational_modules = ("attentions", "tasks", "organizations")
    follow_modules = ("goals", "positions", "items", "achievements", "reports", "periods")
    maintenance_keys = crud_keys - {"users", "roles"} - set(operational_modules) - set(goal_modules)
    # Mantener el catálogo de ítems accesible desde Metas y resultados.
    grouped_modules = set(goal_modules) | set(operational_modules) | maintenance_keys
    return {
        # Página abierta dentro de la ventana emergente (portal.modal).
        "sgr_active_period": active_period(request) if request.user.is_authenticated else None,
        "sgr_periods": available_periods() if request.user.is_authenticated else (),
        "sgr_embed": request.GET.get("modal") == "1",
        # Avisos sin leer + alertas rápidas sin revisar (campana de la barra).
        "sgr_badge_count": _badge_count(request),
        "sgr_access": info,
        "sgr_role": info.role,
        "sgr_allowed_delegations": allowed,
        "sgr_active_delegation": active,
        "sgr_active_is_all": is_all,
        "sgr_active_code": active_code,
        "sgr_active_name": active_name,
        "sgr_badge_dc": dc,
        "sgr_badge_dm": dm,
        "sgr_can_switch_delegation": can_switch,
        "sgr_can_view_tasks": info.can("tasks", "view"),
        "sgr_can_view_users": info.can("users", "view"),
        "sgr_can_view_organizations": info.can("organizations", "view"),
        "sgr_menu": [item for item in menu if item["key"] not in grouped_modules],
        "sgr_goal_menu": [item for item in menu if item["key"] in goal_modules],
        "sgr_operational_menu": [item for item in menu if item["key"] in operational_modules],
        "sgr_goal_modules": goal_modules,
        "sgr_can_assign_goals": info.can("goals", "edit") and info.role.scope != "own_records",
        "sgr_maintenance": [item for item in menu if item["key"] in maintenance_keys],
        "sgr_can_view_tubes": info.can("achievements", "view"),
        "sgr_can_view_letters": bool(
            info.role
            and info.can("achievements", "view")
            and access.can_access_letters(request.user)
        ),
        "sgr_display_name": display_name,
        "sgr_initials": initials,
        "sgr_profile": profile,
        "sgr_messages": flashed,
    }
