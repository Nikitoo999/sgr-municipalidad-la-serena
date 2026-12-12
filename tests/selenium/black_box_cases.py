"""Recorridos de EV4 ejecutados contra las páginas reales del SGR."""

import re
from contextlib import contextmanager
from decimal import Decimal
from tempfile import TemporaryDirectory
from urllib.parse import parse_qs, urlsplit

from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.core.cache import cache
from django.test import override_settings
from PIL import Image
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.edge.options import Options
from selenium.webdriver.support import expected_conditions as ec
from selenium.webdriver.support.ui import Select, WebDriverWait

from dashboard_regressions import DashboardRegressions
from scenarios import (
    ACTIVITY, CONTACT_PHONE, DESCRIPTION, GOAL, INDICATOR, ITEM, PASSWORD, ROLE_NAME, Scenario, rut, synthetic_pdf,
)
from sgr_core.models import Role


class EnvironmentBlocked(Exception):
    """Un prerrequisito externo impide ejecutar el recorrido."""


class Browser:
    def __init__(self, driver, url, record, capture):
        self.edge = driver
        self.base = url
        self.wait = WebDriverWait(driver, 10)
        self.record = record
        self.capture = capture

    @property
    def path(self):
        return urlsplit(self.edge.current_url).path

    def open(self, path):
        self.edge.get(self.base + path)

    def visible(self, selector):
        return self.wait.until(ec.visibility_of_element_located((By.CSS_SELECTOR, selector)), selector)

    def click(self, selector):
        self.wait.until(ec.element_to_be_clickable((By.CSS_SELECTOR, selector)), selector).click()

    def enter(self, selector, value):
        field = self.visible(selector)
        field.clear()
        field.send_keys(value)
        return field

    def select(self, selector, value):
        def option_ready(driver):
            field = driver.find_element(By.CSS_SELECTOR, selector)
            if field.is_enabled():
                return next((o for o in Select(field).options if o.get_attribute("value") == str(value)
                             and o.is_enabled()), False)

        self.wait.until(option_ready, f"Opción {value} en {selector}").click()

    def contains(self, selector, expected):
        self.wait.until(ec.text_to_be_present_in_element((By.CSS_SELECTOR, selector), expected), selector)
        return self.visible(selector).text

    def status(self):
        return self.edge.execute_script("return performance.getEntriesByType('navigation')[0]?.responseStatus")

    def described(self, text):
        self.record["observed"].append(text)

    def require_alert_assets(self):
        if not self.edge.execute_script("return typeof window.Swal?.fire === 'function'"):
            raise EnvironmentBlocked("Edge no pudo cargar SweetAlert2 desde el CDN usado por la interfaz.")

    def alert(self, text, *, dismiss=True):
        self.require_alert_assets()
        message = self.contains(".swal2-html-container", text)
        self.described(message)
        if dismiss:
            self.click(".swal2-confirm")
            self.wait.until(ec.invisibility_of_element_located((By.CSS_SELECTOR, ".swal2-popup")))
        return message

    def login(self, username, password=PASSWORD):
        self.open("/login/")
        self.enter("#id_username", username)
        self.enter("#id_password", password)
        self.click("#loginBtn")
        if password == PASSWORD:
            self.wait.until(lambda _: self.path == "/inicio/", "El login válido debe llegar a /inicio/")
            self.visible("#userMenuBtn")

    def logout(self):
        self.require_alert_assets()
        self.click("#userMenuBtn")
        self.click("#logoutForm button[type=submit]")
        self.contains(".swal2-title", "¿Cerrar sesión?")
        self.click(".swal2-confirm")
        self.visible("#loginForm")

    def check_private_redirect(self, path):
        self.open(path)
        self.visible("#loginForm")
        assert self.path == "/login/", f"{path} no redirigió al login: {self.path}"
        assert parse_qs(urlsplit(self.edge.current_url).query).get("next") == [path]
        assert not self.edge.find_elements(By.ID, "userMenuBtn"), "Se mostró un menú privado"
        self.described(f"{path} redirigió al login con next={path}, sin menú privado.")

    def search_attention(self, value):
        search = self.enter("#q", value)
        search.send_keys(Keys.ENTER)
        self.wait.until(lambda _: parse_qs(urlsplit(self.edge.current_url).query).get("q") == [value])
        self.visible("#attentionResults")
        return self.edge.find_elements(By.CSS_SELECTOR, "#attentionResults tr[data-attention-id]")

    def focus_evidence(self, element):
        self.edge.execute_script("arguments[0].scrollIntoView({block: 'center'});", element)


class BlackBoxTests(DashboardRegressions, StaticLiveServerTestCase):
    host = "127.0.0.1"
    run_data = None

    @contextmanager
    def browser(self, record, folder):
        with TemporaryDirectory(prefix="edge-", dir=folder, ignore_cleanup_errors=True) as profile:
            options = Options()
            if not self.run_data["visible"]:
                options.add_argument("--headless=new")
            options.add_argument("--window-size=1440,1000")
            options.add_argument(f"--user-data-dir={profile}")
            options.add_argument("--no-first-run")
            options.add_argument("--disable-background-networking")
            with webdriver.Edge(options=options) as driver:
                driver.set_page_load_timeout(30)
                record["edge"] = driver.capabilities["browserVersion"]
                record["edgedriver"] = driver.capabilities.get("msedge", {}).get("msedgedriverVersion")
                yield Browser(driver, self.live_server_url, record, lambda name: self.capture(driver, record, name))

    def capture(self, driver, record, checkpoint):
        path = self.run_data["screens"] / f"{record['id']}-{checkpoint}.png"
        if not driver.save_screenshot(str(path)):
            raise RuntimeError(f"No se pudo guardar la captura {checkpoint}")
        record["screenshots"].append(path.relative_to(self.run_data["root"]).as_posix())

    def run_case(self, action):
        from run_black_box import record_case

        case_id = self._testMethodName.removeprefix("test_").replace("_", "-").upper()
        folder = self.run_data["runtime"] / case_id
        folder.mkdir(parents=True, exist_ok=True)
        with record_case(self.run_data, case_id) as record:
            with self.browser(record, folder) as page:
                try:
                    with override_settings(MEDIA_ROOT=folder / "media"):
                        cache.clear()
                        scenario = Scenario()
                        record["stage"] = "interfaz"
                        action(page, scenario, folder)
                        page.capture("aprobado")
                except Exception:
                    try:
                        record["last_page"] = page.path
                        record["last_http_status"] = page.status()
                        page.capture("incidencia")
                    except Exception as capture_error:
                        record["capture_error"] = str(capture_error)
                    raise

    def test_cn_01(self):
        def flow(page, scenario, _folder):
            name = scenario.worker.full_name
            page.record["inputs"].update(usuario=scenario.worker.user.username, clave="válida de prueba")
            page.login(scenario.worker.user.username)
            shown = page.visible("#userMenuBtn .who-tx strong").text
            assert shown == name, f"Nombre mostrado: {shown!r}, esperado: {name!r}"
            page.described(f"Destino /inicio/. Nombre del menú: {shown}.")
        self.run_case(flow)

    def test_cn_02(self):
        def flow(page, scenario, _folder):
            page.record["inputs"].update(usuario=scenario.worker.user.username, clave="incorrecta de prueba")
            page.login(scenario.worker.user.username, "EV4-Incorrecta!22")
            page.alert("El usuario o la contraseña no son correctos.", dismiss=False)
            page.capture("mensaje")
            page.check_private_redirect("/inicio/")
        self.run_case(flow)

    def test_cn_03(self):
        def flow(page, scenario, _folder):
            admin = scenario.admin()
            Role.objects.create(code="ROL99", name=ROLE_NAME)
            page.record["inputs"].update(administrador=admin.username, funcionario=scenario.worker.user.username,
                                         ruta="/roles/", rol=ROLE_NAME)
            page.login(admin.username)
            page.open("/roles/")
            assert page.status() == 200
            page.contains("main", ROLE_NAME)
            page.described("El administrador vio el rol ficticio en el listado.")
            page.capture("administrador")
            page.logout()
            page.login(scenario.worker.user.username)
            assert not page.edge.find_elements(By.CSS_SELECTOR, "#side a[href='/roles/']"), "El menú expuso Roles"
            page.open("/roles/")
            assert page.status() == 403, f"Roles devolvió HTTP {page.status()}"
            page.contains("main", "Acceso restringido")
            assert ROLE_NAME not in page.visible("main").text
            page.described("El menú del funcionario omitió Roles. La ruta respondió 403 sin el rol ficticio.")
        self.run_case(flow)

    def test_cn_04(self):
        def flow(page, scenario, _folder):
            delegate = scenario.employee("qa-delegado", 2, "Delegado QA", scenario.north, "ROL03")
            north, south = scenario.territorial_attentions()
            page.record["inputs"].update(usuario=delegate.user.username, folio_norte=north.number, folio_sur=south.number)
            page.login(delegate.user.username)
            page.open("/atenciones/")
            rows = page.search_attention(north.number)
            assert len(rows) == 1 and north.number in rows[0].text
            rows[0].find_element(By.CSS_SELECTOR, "a[aria-label^='Ver detalle']").click()
            assert page.status() == 200 and page.path == f"/atenciones/{north.pk}/"
            page.contains("main h1", north.number)
            page.described(f"{north.number} se pudo listar y consultar.")
            page.capture("delegacion-autorizada")
            page.open("/atenciones/")
            assert not page.search_attention(south.number), "La búsqueda mostró filas ajenas"
            page.contains("#attentionResults", "No encontramos resultados")
            page.capture("busqueda-sin-filas")
            page.open(f"/atenciones/{south.pk}/")
            assert page.status() in (403, 404), f"El detalle ficticio ajeno respondió HTTP {page.status()}"
            text = page.visible("main").text
            assert south.number not in text and "Atención ficticia de QA Sur" not in text
            page.described(f"{south.number} no apareció en búsqueda. Su detalle respondió HTTP {page.status()}.")
        self.run_case(flow)

    @staticmethod
    def enter_attention(page, kind, subtype, name, identification, description):
        page.open("/atenciones/nuevo/")
        page.enter("#id_neighbor_rut", identification)
        page.enter("#id_neighbor_name", name)
        page.enter("#id_neighbor_phone", CONTACT_PHONE)
        page.select("#id_attention_type", kind.pk)
        page.select("#id_attention_subtype", subtype.pk)
        page.enter("#id_description", description)
        page.click("#saveBtn")

    def test_cn_05(self):
        def flow(page, scenario, _folder):
            kind, subtype = scenario.attention_catalog()
            name, identification = "Persona Ficticia Válida", rut(21)
            page.record["inputs"].update(usuario=scenario.worker.user.username, nombre=name, rut=identification,
                                         contacto=CONTACT_PHONE, tipo=kind.name, subtipo=subtype.name,
                                         descripcion=DESCRIPTION)
            page.login(scenario.worker.user.username)
            self.enter_attention(page, kind, subtype, name, identification, DESCRIPTION)
            page.wait.until(lambda _: page.path == "/atenciones/", "La atención válida debe volver al listado")
            page.alert("ingresada correctamente")
            rows = page.search_attention(name)
            assert len(rows) == 1 and name in rows[0].text, f"Filas del solicitante: {len(rows)}"
            folio = re.search(r"\bATN-\d{4}\b", rows[0].text)
            assert folio, "El listado no mostró un folio ATN de cuatro dígitos"
            rows = page.search_attention(folio.group())
            assert len(rows) == 1 and name in rows[0].text
            page.capture("busqueda-por-folio")
            rows[0].find_element(By.CSS_SELECTOR, "a[aria-label^='Ver detalle']").click()
            page.contains("main h1", folio.group())
            assert page.visible("#id_description").get_property("value") == DESCRIPTION
            contact = page.visible("#f_sol").get_property("value")
            assert all(value in contact for value in (name, identification, CONTACT_PHONE)), contact
            assert Select(page.visible("#id_attention_type")).first_selected_option.text.endswith(kind.name)
            assert Select(page.visible("#id_attention_subtype")).first_selected_option.text.endswith(subtype.name)
            page.described(f"{folio.group()} corresponde a una sola fila. El detalle conserva solicitante, RUT, "
                           "teléfono, tipo, subtipo y descripción.")
        self.run_case(flow)

    def test_cn_06(self):
        def flow(page, scenario, _folder):
            kind, subtype = scenario.attention_catalog()
            name, identification = "Persona Ficticia Negativa", rut(22)
            page.record["inputs"].update(usuario=scenario.worker.user.username, nombre=name, rut=identification,
                                         contacto=CONTACT_PHONE, tipo=kind.name, subtipo=subtype.name,
                                         descripcion="Corta")
            page.login(scenario.worker.user.username)
            self.enter_attention(page, kind, subtype, name, identification, "Corta")
            page.require_alert_assets()
            page.contains(".swal2-title", "Revisa los campos marcados")
            page.click(".swal2-confirm")
            page.wait.until(ec.invisibility_of_element_located((By.CSS_SELECTOR, ".swal2-popup")))
            warning = page.contains("#id_description-e", "al menos 10 caracteres")
            assert page.path == "/atenciones/nuevo/"
            page.described(warning)
            page.focus_evidence(page.visible("#id_description-e"))
            page.capture("validacion")
            page.open("/atenciones/")
            assert not page.search_attention(name), "Se encontró una atención con descripción inválida"
            page.described("La búsqueda del solicitante no devolvió filas ni folio.")
        self.run_case(flow)

    def test_seg_02(self):
        def flow(page, scenario, _folder):
            kind, subtype = scenario.attention_catalog()
            name = "Persona Ficticia Marcador"
            marker = '<ev4-marcador data-prueba="texto">Comprobación inocua</ev4-marcador>'
            page.record["inputs"]["marcador_inerte"] = marker
            page.login(scenario.worker.user.username)
            self.enter_attention(page, kind, subtype, name, rut(25), marker)
            page.wait.until(lambda _: page.path == "/atenciones/")
            page.alert("ingresada correctamente")
            rows = page.search_attention(name)
            assert len(rows) == 1
            rows[0].find_element(By.CSS_SELECTOR, "a[aria-label^='Ver detalle']").click()
            field = page.visible("#id_description")
            assert field.get_property("value") == marker
            assert not page.edge.find_elements(By.CSS_SELECTOR, "ev4-marcador")
            page.focus_evidence(field)
            page.described("El detalle conservó el marcador como texto literal y no creó un elemento del marcador en el DOM.")
        self.run_case(flow)

    def test_cn_07(self):
        def flow(page, scenario, _folder):
            admin = scenario.admin()
            position, _item = scenario.matrix()
            page.record["inputs"].update(usuario=admin.username, periodo=scenario.period.name, delegacion="QA Norte",
                                         cargo=position.name, funcionario=scenario.worker.full_name, meta=GOAL,
                                         indicador=INDICATOR, unidad="visitas", base=0, objetivo="25,00",
                                         ponderacion="35,00 %", meta_matriz="10,00")
            page.login(admin.username)
            page.open("/metas-institucionales/nueva/")
            page.enter("#id_name", GOAL)
            page.enter("#id_weight", "35")
            page.select("#id_period", scenario.period.pk)
            page.select("#id_delegation", scenario.north.pk)
            for field, value in (("name", INDICATOR), ("unit_of_measure", "visitas"), ("baseline", "0"), ("target_value", "25")):
                page.enter(f"#id_items-0-{field}", value)
            page.click(".goal-form button[type=submit]")
            page.wait.until(lambda _: re.fullmatch(r"/metas-institucionales/\d+/", page.path),
                            "La creación debe llevar al detalle de la meta")
            page.contains("main h1", GOAL)
            indicator = page.contains("main section.card li", INDICATOR)
            assert re.search(r"\b25[,.]00 visitas\b", indicator), indicator
            page.described(indicator)
            page.alert("Meta guardada.")
            page.capture("meta-creada")
            page.open("/metas-institucionales/asignar/")
            for field, value in (("period", scenario.period.pk), ("delegation", scenario.north.pk),
                                 ("position", position.pk), ("employee", scenario.worker.pk)):
                page.select(f"#id_{field}", value)
            page.click(".goal-form button[type=submit]")
            page.alert("Funcionarios asignados: 1. Ya asignados: 0.", dismiss=False)
            page.capture("asignacion")
            page.open("/cumplimiento/")
            card = f"#func-{scenario.worker.pk}"
            page.contains(f"{card} h2", scenario.worker.full_name)
            row = page.visible(f"{card} tbody tr")
            cells = [cell.text for cell in row.find_elements(By.TAG_NAME, "td")]
            assert cells[0] == ITEM and Decimal(cells[2].replace(",", ".")) == Decimal("10.00"), cells
            page.focus_evidence(row)
            page.described(f"Cumplimiento muestra {ITEM} con meta {cells[2]}.")
        self.run_case(flow)

    def test_cn_08(self):
        def flow(page, scenario, folder):
            _position, item = scenario.matrix()
            task = scenario.task(scenario.period)
            reviewer = scenario.employee("qa-revisor", 3, "Revisor QA", scenario.north, "ROL02")
            reviewer.authorized_delegations.add(scenario.north)
            jpeg = folder / "foto-ev4.jpeg"
            png = folder / "foto-ev4.png"
            pdf = folder / "documento-ev4.pdf"
            Image.new("RGB", (80, 60), (105, 20, 40)).save(jpeg, format="JPEG")
            Image.new("RGB", (80, 60), (20, 85, 105)).save(png, format="PNG")
            synthetic_pdf(pdf)
            files = {"JPEG": jpeg, "PNG": png, "PDF": pdf}
            page.record["inputs"].update(usuario=scenario.worker.user.username, revisor=reviewer.user.username,
                                         fecha=scenario.activity_date.isoformat(), item=ITEM,
                                         contacto="Contacto QA", telefono=CONTACT_PHONE,
                                         archivos=[dict(actividad=f"{ACTIVITY} {kind}", formato=kind,
                                                        archivo=file.name, bytes=file.stat().st_size)
                                                   for kind, file in files.items()])
            page.login(scenario.worker.user.username)
            page.open("/agenda-tareas/")
            for kind in files:
                self.register_agenda_activity(page, task.pk, item.pk, scenario.activity_date, kind)
            for kind, file in files.items():
                self.upload_agenda_evidence(page, kind, file)
                if kind == "PDF":
                    page.alert("No se pudo subir la evidencia: Envíe una imagen válida.", dismiss=False)
                    page.capture("pdf-rechazado")
                    page.click(".swal2-confirm")
                    page.wait.until(ec.invisibility_of_element_located((By.CSS_SELECTOR, ".swal2-popup")))
                    self.assert_no_pdf_evidence(page)
                    page.described("La actividad del PDF quedó sin enlace de archivo.")
                else:
                    page.alert("Evidencia guardada")
                    self.check_agenda_photo(page, kind, file.name, "Sin validar")
                    page.capture(f"{kind.lower()}-en-revision")

            page.logout()
            page.login(reviewer.user.username)
            page.open("/agenda-tareas/")
            self.assert_no_pdf_evidence(page)
            page.described("La actividad del PDF tampoco ofrece una opción de revisión al verificador.")
            for kind in ("JPEG", "PNG"):
                row = self.agenda_row(page, kind)
                code = row.find_element(By.TAG_NAME, "td").text.split(" · ", 1)[0]
                assert re.fullmatch(r"ACT-\d{6}", code), code
                review = row.find_element(By.CSS_SELECTOR, "form[action$='/validar/']")
                review.find_element(By.NAME, "code").send_keys(code)
                review.find_element(By.CSS_SELECTOR, "button[value=approved]").click()
                page.alert("validada")
                self.check_agenda_photo(page, kind, files[kind].name, "Validada")
                page.capture(f"{kind.lower()}-validada")
        self.run_case(flow)

    @staticmethod
    def agenda_row(page, kind):
        selector = (By.XPATH, f"//main//table/tbody/tr[td[1][contains(., '{ACTIVITY} {kind}')]]")
        return page.wait.until(ec.visibility_of_element_located(selector), f"Actividad Agenda {kind}")

    def register_agenda_activity(self, page, task_id, item_id, date, kind):
        page.enter(f"#nombre-{task_id}", f"{ACTIVITY} {kind}")
        date_control = page.visible(f"#fecha-{task_id}")
        for part in date.strftime("%d/%m/%Y").split("/"):
            date_control.send_keys(part)
        assert date_control.get_property("value") == date.isoformat(), "Fecha de Agenda no ingresada"
        page.enter(f"#cn-{task_id}", "Contacto QA")
        page.enter(f"#cp-{task_id}", CONTACT_PHONE)
        page.select(f"#item-{task_id}", item_id)
        page.click("form[action$='/actividades/nueva/'] button[type=submit]")
        page.alert("Actividad registrada")
        self.agenda_row(page, kind)

    def upload_agenda_evidence(self, page, kind, path):
        row = self.agenda_row(page, kind)
        upload = row.find_element(By.CSS_SELECTOR, "form[enctype='multipart/form-data']")
        file_input = upload.find_element(By.CSS_SELECTOR, "input[type=file][name=file]")
        declared = file_input.get_attribute("accept").split(",")
        assert {value.strip().lower() for value in declared} == {"image/jpeg", "image/png"}, declared
        file_input.send_keys(str(path))
        upload.find_element(By.CSS_SELECTOR, "button[type=submit]").click()

    def check_agenda_photo(self, page, kind, filename, expected_badge):
        row = self.agenda_row(page, kind)
        evidence_cell = row.find_element(By.CSS_SELECTOR, "td:nth-child(4)")
        link = evidence_cell.find_element(By.CSS_SELECTOR, "a[href*='/media/']")
        assert link.is_displayed() and urlsplit(link.get_attribute("href")).path.endswith(filename)
        status = evidence_cell.find_element(By.CSS_SELECTOR, ".badge").text
        assert status == expected_badge, f"{kind}: estado observado {status!r}"
        page.focus_evidence(row)
        page.described(f"{kind}: {filename} tiene enlace visible y estado «{status}».")

    def assert_no_pdf_evidence(self, page):
        row = self.agenda_row(page, "PDF")
        evidence_cell = row.find_element(By.CSS_SELECTOR, "td:nth-child(4)")
        assert evidence_cell.text.strip() == "Sin evidencia", evidence_cell.text
        assert not evidence_cell.find_elements(By.CSS_SELECTOR, "a[href], form[action$='/validar/']")

    def test_cn_09(self):
        def flow(page, scenario, _folder):
            earlier = scenario.period_results()
            page.record["inputs"].update(usuario=scenario.worker.user.username, periodo_a=earlier.name,
                                         periodo_b=scenario.period.name, resultados=["40,00 %", "80,00 %"])
            page.login(scenario.worker.user.username)
            page.open("/cumplimiento/")
            for period, percent, checkpoint in ((earlier, 40, "periodo-a"), (scenario.period, 80, "periodo-b")):
                page.select("#periodSel", period.pk)
                selector = f"#func-{scenario.worker.pk} p strong"
                page.wait.until(lambda _: re.search(rf"Cumplimiento: {percent}[,.]00 %", page.visible(selector).text))
                assert page.path == "/cumplimiento/"
                assert Select(page.visible("#periodSel")).first_selected_option.text == period.name
                page.described(f"{period.name}: {page.visible(selector).text}.")
                page.capture(checkpoint)
            page.edge.refresh()
            assert Select(page.visible("#periodSel")).first_selected_option.text == scenario.period.name
            assert re.search(r"Cumplimiento: 80[,.]00 %", page.visible(selector).text)
            page.described("Después de recargar permanecieron QA B y su 80,00 %.")
        self.run_case(flow)

    def test_cn_10(self):
        def flow(page, scenario, _folder):
            paths = ("/inicio/", "/atenciones/")
            page.record["inputs"].update(usuario=scenario.worker.user.username, rutas=list(paths),
                                         accion="Salir desde el menú de usuario")
            page.login(scenario.worker.user.username)
            for path in paths:
                page.open(path)
                assert page.path == path and page.status() == 200
                page.visible("#userMenuBtn")
            page.logout()
            page.described("El cierre se ejecutó con Salir desde el menú, tras verificar acceso a ambas vistas.")
            for index, path in enumerate(paths):
                page.check_private_redirect(path)
                page.capture(f"ruta-protegida-{index + 1}")
        self.run_case(flow)
