"""Regresión en Edge de las cuatro correcciones del commit 6b8c95b."""

import re
from datetime import timedelta

from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as ec

from operaciones.models import Attention, TubeEntry
from sgr_core.models import Period


DASHBOARD_CASES = {
    "MD-01": {
        "title": "Cabecera estrecha",
        "requirement": "Controles de la cabecera accesibles en pantalla estrecha.",
        "expected": "A 320 y 390 px no hay desborde horizontal con códigos DELnn y con códigos largos admitidos. Menú, delegación, período, avisos y perfil quedan visibles.",
        "security": "Usabilidad y acceso a los controles.",
    },
    "MD-02": {
        "title": "Controles de formularios",
        "requirement": "Formularios de metas utilizables a distintos tamaños.",
        "expected": "Descripción, cargo y funcionario quedan dentro de la tarjeta a 320, 390 y 768 px.",
        "security": "Usabilidad de los formularios.",
    },
    "MD-03": {
        "title": "Rótulo del cumplimiento personal",
        "requirement": "Presentación de cumplimiento coherente con el alcance del perfil.",
        "expected": "El funcionario ve su resultado personal. El administrador ve el resumen municipal y el puntaje de equipo.",
        "security": "Integridad de la presentación.",
    },
    "MD-04": {
        "title": "Rótulo de registros prioritarios",
        "requirement": "El texto de Inicio debe representar el conteo de prioridades del período.",
        "expected": "Inicio rotula registros abiertos con prioridad, muestra el total del período y ofrece el enlace cuando hay tubos activos.",
        "security": "Integridad de los indicadores.",
    },
}


def set_viewport(page, width):
    page.edge.execute_cdp_cmd("Emulation.setDeviceMetricsOverride", {
        "width": width, "height": 960, "deviceScaleFactor": 1, "mobile": width < 900,
    })


def measure_layout(page, container, selectors):
    return page.edge.execute_script("""
        const viewport = document.documentElement.clientWidth;
        const outer = document.querySelector(arguments[0]).getBoundingClientRect();
        return {
            viewport, window: window.innerWidth, page: document.documentElement.scrollWidth,
            container: { left: outer.left, right: outer.right },
            delegationFlex: getComputedStyle(document.querySelector(".deleg-switch")).flex,
            controls: Object.fromEntries(arguments[1].map(selector => {
                const rect = document.querySelector(selector).getBoundingClientRect();
                return [selector, { left: rect.left, right: rect.right, width: rect.width }];
            }))
        };
        """, container, selectors)


class DashboardRegressions:
    def test_md_01(self):
        def flow(page, scenario, _folder):
            widths = (320, 390, 1024, 1440)
            controls = ["#ctxSel", "#periodSel", ".bell-link", "#userMenuBtn"]
            variants = {"canonico": ("DEL01", "DEL02"), "largo": ("QANORTE", "QASUR")}
            page.record["inputs"].update(perfil="Administrador QA", anchos_css=widths, codigos=variants)
            page.record["measurements"] = []
            defects = []
            previous = Period.objects.create(
                name="QA A", start_date=scenario.period.start_date - timedelta(days=14),
                end_date=scenario.period.start_date - timedelta(days=1), quarter=scenario.period.quarter,
                status="Cerrado",
            )
            page.login(scenario.admin().username)
            for name, codes in variants.items():
                for delegation, code in zip((scenario.north, scenario.south), codes):
                    delegation.code = code
                    delegation.save(update_fields=["code"])
                for width in widths:
                    widgets = ["#menuBtn", *controls] if width < 900 else ["#side a[href='/inicio/']", *controls]
                    set_viewport(page, width)
                    page.open("/inicio/")
                    for selector in widgets:
                        page.visible(selector)
                    geometry = measure_layout(page, "header.top", widgets)
                    page.record["measurements"].append({"variant": name, **geometry})
                    page.capture(f"cabecera-{name}-{width}")
                    outside = [selector for selector, rect in geometry["controls"].items()
                               if not (rect["width"] > 0 and 0 <= rect["left"] < rect["right"] <= geometry["viewport"])]
                    wrong_mobile_width = width < 900 and geometry["viewport"] != width
                    if wrong_mobile_width or geometry["page"] > geometry["viewport"] or outside:
                        note = f"{name}, {width} px: página de {geometry['page']} px, fuera de ventana: {outside}."
                        defects.append(note)
                        page.described(note)
                    else:
                        self.exercise_header(page, scenario.north.pk, previous.pk, scenario.period.pk, width)
                        page.described(f"{name}, {width} px: navegación, delegación, período, avisos y perfil operativos.")
            if defects:
                page.record["classification"] = "Incidencia visual reproducida"
            assert not defects, " ".join(defects)
        self.run_case(flow)

    @staticmethod
    def exercise_header(page, delegation, previous, current, width):
        if width < 900:
            page.click("#menuBtn")
            page.wait.until(lambda _: page.visible("#menuBtn").get_attribute("aria-expanded") == "true")
            page.edge.switch_to.active_element.send_keys("\ue00c")
            page.wait.until(lambda _: page.visible("#menuBtn").get_attribute("aria-expanded") == "false")
        else:
            page.click("#side a[href='/inicio/']")
            page.contains("main h1", "Hola")
        page.click("#userMenuBtn")
        page.visible("#userDropdown")
        page.click("#userMenuBtn")
        context = page.visible("#ctxSel")
        page.select("#ctxSel", delegation)
        page.wait.until(ec.staleness_of(context))
        page.wait.until(lambda _: page.visible("#ctxSel").get_property("value") == str(delegation))
        geometry = measure_layout(page, "header.top", ["#ctxSel", "#userMenuBtn"])
        assert geometry["page"] <= geometry["viewport"]
        assert geometry["controls"]["#userMenuBtn"]["right"] <= geometry["viewport"]
        context = page.visible("#ctxSel")
        page.select("#ctxSel", "ALL")
        page.wait.until(ec.staleness_of(context))
        page.wait.until(lambda _: page.visible("#ctxSel").get_property("value") == "ALL")
        page.select("#periodSel", previous)
        page.contains("#ritmoTitle", "QA A")
        page.select("#periodSel", current)
        page.contains("#ritmoTitle", "QA B")
        page.click(".bell-link")
        page.wait.until(lambda _: page.path == "/avisos/")

    def test_md_02(self):
        def flow(page, scenario, _folder):
            scenario.matrix()
            forms = {
                "creacion": ("/metas-institucionales/nueva/", ["#id_description"]),
                "asignacion": ("/metas-institucionales/asignar/", ["#id_position", "#id_employee"]),
            }
            widths = (320, 390, 768)
            page.record["inputs"].update(perfil="Administrador QA", anchos_css=widths,
                                         rutas=[path for path, _ in forms.values()])
            page.record["measurements"] = []
            page.login(scenario.admin().username)
            for width in widths:
                set_viewport(page, width)
                for name, (path, selectors) in forms.items():
                    page.open(path)
                    for selector in selectors:
                        page.visible(selector)
                    geometry = measure_layout(page, "form.goal-form", selectors)
                    page.record["measurements"].append({"form": name, **geometry})
                    assert geometry["viewport"] == width, geometry
                    card = geometry["container"]
                    for selector, rect in geometry["controls"].items():
                        assert rect["width"] > 0 and card["left"] < rect["left"] < rect["right"] < card["right"], (
                            selector, geometry,
                        )
                    page.focus_evidence(page.visible(selectors[0]))
                    page.capture(f"{name}-{width}")
                    page.described(f"{name.capitalize()} a {width} px mantuvo sus campos dentro de la tarjeta.")
        self.run_case(flow)

    def test_md_03(self):
        def flow(page, scenario, _folder):
            scenario.period_results()
            admin = scenario.admin()
            page.record["inputs"].update(periodo="QA B", perfiles=["Funcionario QA", "Administrador QA"])
            page.login(scenario.worker.user.username)
            page.open("/cumplimiento/")
            personal = page.contains(f"#func-{scenario.worker.pk} p strong", "Cumplimiento:")
            assert re.search(r"\b80[.,]00 %", personal), personal
            assert not page.edge.find_elements(By.ID, "teamTitle")
            assert "Puntaje del equipo" not in page.visible("main").text
            page.described(f"Funcionario: {personal} y ausencia del resumen de equipo.")
            page.capture("personal")
            page.logout()
            page.login(admin.username)
            page.open("/cumplimiento/")
            page.contains("#teamTitle", "Resumen municipal")
            team = page.contains("section[aria-labelledby='teamTitle'] p strong", "Puntaje del equipo:")
            page.described(f"Administrador: resumen municipal y «{team}».")
            page.capture("equipo")
        self.run_case(flow)

    def test_md_04(self):
        def flow(page, scenario, _folder):
            admin = scenario.admin()
            previous = Period.objects.create(
                name="QA A", start_date=scenario.period.start_date - timedelta(days=14),
                end_date=scenario.period.start_date - timedelta(days=1),
                quarter=scenario.period.quarter, status="Cerrado",
            )
            active, earlier = scenario.territorial_attentions()
            Attention.objects.filter(pk=active.pk).update(intake_period=scenario.period, priority=True)
            Attention.objects.filter(pk=earlier.pk).update(intake_period=previous, priority=True)
            TubeEntry.objects.create(
                title="Compromiso prioritario QA", delegation=scenario.north, responsible=scenario.worker,
                request_date=scenario.today, due_date=scenario.today, intake_period=scenario.period, priority=True,
            )
            Attention.objects.create(
                neighbor=active.neighbor, delegation=scenario.north, attention_type=active.attention_type,
                attention_subtype=active.attention_subtype, description="Control QA resuelto",
                intake_period=scenario.period, priority=True, status="resolved", responsible=scenario.worker.user,
            )
            page.record["inputs"].update(periodos=["QA B en curso", "QA A cerrado"],
                                         registros=["Atención abierta prioritaria", "Tubo abierto prioritario",
                                                    "Atención resuelta prioritaria de control"])
            page.login(admin.username)
            for period, count, has_tubes in ((scenario.period, 2, True), (previous, 1, False)):
                page.open(f"/inicio/?periodo={period.pk}")
                page.contains("#ritmoTitle", period.name)
                note = page.visible("main .scope[role=note]")
                assert re.match(rf"^Registros abiertos con prioridad\s*·\s*{count}\b", note.text), note.text
                assert "trimestre anterior" not in note.text
                assert bool(note.find_elements(By.CSS_SELECTOR, "a[href$='?prio=1']")) == has_tubes
                kpi = page.wait.until(ec.visibility_of_element_located((
                    By.XPATH, "//*[@id='ritmoTitle']/ancestor::section//div[span='Registros abiertos prioritarios']/strong",
                )))
                assert kpi.text == str(count), kpi.text
                page.described(f"{period.name} ({period.status}): «{note.text}». Tarjeta KPI: {kpi.text}.")
                page.capture(f"prioridad-{period.name[-1].lower()}")
        self.run_case(flow)
