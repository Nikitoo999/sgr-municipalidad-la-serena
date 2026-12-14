"""Panel de gestión: ritmo del período y gráficos (preview "Inicio y Ritmo").

- Ritmo: día hábil actual del trimestre, avance real frente al esperado,
  semáforo y ritmo sugerido (registros por día hábil para cerrar al 100 %).
  Es personal si el usuario es un funcionario evaluado; si no, del equipo
  visible (delegación activa).
- Gráficos (HU-17): curva acumulada real vs. esperada, cumplimiento por ítem y
  estado de los tubos. Se dibujan en SVG en el servidor (sin librerías externas).
"""

from bisect import bisect_left
from collections import Counter, defaultdict
from decimal import Decimal

from django.db.models import Q
from django.utils import timezone

from operaciones.calculos import (
    TOPE_CUMPLIMIENTO, calcular_cumplimiento, dias_habiles,
    resumen_equipo, semaforo,
)
from operaciones.metas import con_asignaciones, matrices_del_periodo
from django.db.models import Q

from operaciones.models import TubeEntry
from operaciones.periodos import tubos_del_periodo
from operaciones.resultados_metas import cierre_de_metas

from . import access
from .period_context import operational_records

CERO = Decimal("0")


def _resultados(request, period, hoy, comparar):
    from .goals_views import funcionarios_del_alcance

    info = access.get_access(request)
    if not info.can("achievements", "view"):
        return []
    employees = funcionarios_del_alcance(request, period, comparar=comparar)
    snapshot = cierre_de_metas(period)
    matrices = None
    if not snapshot:
        employees = con_asignaciones(employees.filter(
            Q(position__is_evaluated=True) | Q(assigned_delegation__isnull=False)
        ), period)
        matrices = matrices_del_periodo(period)
    rows = []
    for emp in employees:
        assigned = next(iter(emp.closed_goal_results if snapshot else emp.period_goal_assignments), None)
        delegation = assigned.delegation if assigned else emp.delegation
        rows.append({
            "employee": emp, "delegation": delegation,
            "position_name": (assigned.position_name if snapshot else assigned.position.name) if assigned else emp.position_label,
            "result": calcular_cumplimiento(emp, period, hoy, delegation_id=delegation.pk, matrices=matrices),
        })
    return rows


def _promedios(results):
    if not results:
        return None, None
    return (
        sum(result["porcentaje"] for result in results) / len(results),
        sum(result["esperado"] for result in results) / len(results),
    )


def comparacion_delegaciones(request, filas):
    groups = defaultdict(list)
    delegations = {d.pk: d for d in access.allowed_delegations(request.user)}
    for row in filas:
        delegation = row["delegation"]
        delegations[delegation.pk] = delegation
        groups[delegation.pk].append(row["result"])
    summary = []
    for delegation in sorted(delegations.values(), key=lambda d: d.name):
        group = groups[delegation.pk]
        with_goals = [row for row in group if row["items"]]
        actual, expected = _promedios(with_goals)
        summary.append({
            "name": delegation.name, "employees": len(group), "evaluated": len(with_goals),
            "actual": actual, "expected": expected * 100 if expected is not None else None,
        })
    return summary


def ritmo_del_periodo(request, periodo, hoy=None, *, comparar=False):
    hoy = hoy or timezone.localdate()
    if periodo is None:
        return None
    info = access.get_access(request)
    alcance = "personal" if info.role and info.role.scope == "own_records" else "equipo"
    filas = _resultados(request, periodo, hoy, comparar)
    habiles = dias_habiles(periodo.start_date, periodo.end_date)
    dia_actual = sum(1 for d in habiles if d <= hoy)
    base = {
        "periodo": periodo, "alcance": alcance, "dia_actual": dia_actual,
        "dias_totales": len(habiles), "quedan": max(len(habiles) - dia_actual, 0),
        "filas": filas, "empleados": [fila["employee"] for fila in filas],
        "cumplimientos": [fila["result"] for fila in filas],
    }
    con_metas = [c for c in base["cumplimientos"] if c["items"]]
    if not con_metas:
        return {**base, "sin_datos": True}
    real, esperado = _promedios(con_metas)
    pendiente = CERO
    for c in con_metas:
        for it in c["items"]:
            if it["es_tubo"]:
                continue
            pendiente += max(Decimal(it["meta"]) - Decimal(it["logrado"] or 0), CERO)
    ritmo = (pendiente / base["quedan"]).quantize(Decimal("0.01")) if base["quedan"] else None
    return {
        **base,
        "sin_datos": False,
        "real_pct": real.quantize(Decimal("0.1")),
        "esperado_pct": (esperado * 100).quantize(Decimal("0.1")),
        "semaforo": semaforo(real / 100, esperado),
        "pendiente": pendiente.quantize(Decimal("0.1")),
        "ritmo_sugerido": ritmo,
        "barra_real": min(real, Decimal("100")).quantize(Decimal("0.1")),
        "barra_esperada": min(esperado * 100, Decimal("100")).quantize(Decimal("0.1")),
    }


def tubos_kpi(request, periodo):
    tubos = operational_records(request)["tubes"]
    if periodo is not None:
        tubos = tubos.filter(tubos_del_periodo(periodo))
    delegation = access.get_active_delegation(request)
    if delegation not in (None, access.ALL_DELEGATIONS):
        tubos = tubos.filter(delegation=delegation)
    info = access.get_access(request)
    if info.role and info.role.scope == "own_records":
        tubos = tubos.filter(Q(responsible__user=request.user) | Q(source_task__assigned_to__user=request.user))
    return tubos


def kpis(request, periodo):
    """Cifras del panel: atenciones, tubos activos, prioritarios."""
    from operaciones.periodos import ATENCION_ABIERTA, TUBO_ABIERTO

    info = access.get_access(request)
    datos = {"atenciones": None, "tubos_activos": None, "prioritarios": 0, "pendientes": 0, "sin_registros": True}
    records = operational_records(request)
    if periodo is not None and info.can("attentions", "view"):
        atenciones = records["attentions"]
        datos["atenciones"] = atenciones.count()
        datos["sin_registros"] = not datos["atenciones"]
        datos["pendientes"] += atenciones.filter(status__in=ATENCION_ABIERTA).count()
        datos["prioritarios"] += atenciones.filter(priority=True, status__in=ATENCION_ABIERTA).count()
    if info.can("achievements", "view"):
        tubos = tubos_kpi(request, periodo)
        datos["tubos_activos"] = tubos.filter(status__in=TUBO_ABIERTO).count()
        datos["pendientes"] += datos["tubos_activos"]
        datos["prioritarios"] += tubos.filter(priority=True, status__in=TUBO_ABIERTO).count()
        datos["sin_registros"] = datos["sin_registros"] and not tubos.exists()
    return datos


# ---------------------------------------------------------------------------
# Gráficos (SVG)
# ---------------------------------------------------------------------------

ANCHO, ALTO, MARGEN = 640, 240, 32


def _puntos(valores, total, maximo):
    """Coordenadas "x,y" de una serie (0..maximo) sobre ``total`` puntos."""
    if not valores:
        return ""
    ancho_util, alto_util = ANCHO - 2 * MARGEN, ALTO - 2 * MARGEN
    pasos = max(total - 1, 1)
    puntos = []
    for i, valor in enumerate(valores):
        x = MARGEN + ancho_util * i / pasos
        y = ALTO - MARGEN - alto_util * min(float(valor), maximo) / maximo
        puntos.append(f"{x:.1f},{y:.1f}")
    return " ".join(puntos)


def serie_ritmo(empleados, periodo, hoy, cumplimientos=None, *, delegation_id=None):
    """Curva acumulada real vs. esperada (% de la meta total del trimestre).

    ``cumplimientos`` (opcional) reutiliza los ya calculados para el ritmo.
    """
    habiles = dias_habiles(periodo.start_date, periodo.end_date)
    if not habiles or not empleados:
        return None
    if cumplimientos is None:
        cumplimientos = [
            calcular_cumplimiento(emp, periodo, hoy, delegation_id=delegation_id)
            for emp in empleados
        ]
    meta_total, por_dia = CERO, Counter()
    for c in cumplimientos:
        items_meta = {it["item"].pk for it in c["items"] if not it["es_tubo"]}
        meta_total += sum((Decimal(it["meta"]) for it in c["items"] if not it["es_tubo"]), CERO)
        for dia, item_id in c["registros"]:
            if item_id in items_meta and dia <= hoy:
                por_dia[dia] += 1
    if meta_total <= 0:
        return None

    # El eje usa días hábiles, pero una aprobación puede ser anterior al
    # inicio calendario del período activado o caer en un día inhábil.
    transcurridos = [dia for dia in habiles if dia <= hoy]
    por_habil = Counter()
    if transcurridos:
        for dia, total in por_dia.items():
            indice = min(bisect_left(transcurridos, dia), len(transcurridos) - 1)
            por_habil[transcurridos[indice]] += total

    real, esperado, acumulado = [], [], 0
    for i, dia in enumerate(habiles, start=1):
        esperado.append(Decimal(i) / Decimal(len(habiles)) * 100)
        if dia <= hoy:
            acumulado += por_habil[dia]
            real.append(Decimal(acumulado) / meta_total * 100)
    maximo = float(max([Decimal(100)] + real))
    return {
        "ancho": ANCHO, "alto": ALTO, "margen": MARGEN,
        "puntos_real": _puntos(real, len(habiles), maximo),
        "puntos_esperado": _puntos(esperado, len(habiles), maximo),
        "real_final": (Decimal(por_dia.total()) / meta_total * 100).quantize(Decimal("0.1")),
        "maximo": round(maximo),
        "y_100": ALTO - MARGEN - (ALTO - 2 * MARGEN) * 100 / maximo,
    }


def barras_items(ritmo):
    """Logro por ítem (propio o promedio del equipo), con tope del 120 %."""
    if not ritmo or ritmo.get("sin_datos"):
        return []
    if ritmo["alcance"] == "personal":
        items = [
            {"nombre": it["item"].name, "pct": (min(it["razon"], TOPE_CUMPLIMIENTO) * 100).quantize(Decimal("0.1"))}
            for it in ritmo["cumplimientos"][0]["items"]
        ]
    else:
        filas = [{"empleado": e, "cumplimiento": c} for e, c in zip(ritmo["empleados"], ritmo["cumplimientos"])]
        equipo = resumen_equipo(filas)
        items = [{"nombre": it["item"].name, "pct": it["logro_pct"]} for it in (equipo or {}).get("items_a_reforzar", [])]
    for it in items:
        it["ancho"] = float(min(it["pct"], Decimal("120"))) / 120 * 100
    return sorted(items, key=lambda x: x["pct"])


def estado_tubos(request):
    from .period_context import active_period

    if not access.get_access(request).can("achievements", "view"):
        return []
    conteo = Counter(tubos_kpi(request, active_period(request)).values_list("status", flat=True))
    if not conteo:
        return []
    total = sum(conteo.values())
    return [
        {"etiqueta": etiqueta, "valor": conteo.get(valor, 0), "ancho": conteo.get(valor, 0) * 100 / total,
         "css": valor}
        for valor, etiqueta in TubeEntry.Status.choices
    ]

