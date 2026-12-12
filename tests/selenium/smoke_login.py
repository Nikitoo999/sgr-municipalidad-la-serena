"""Abre el login local de EV4 en Microsoft Edge y guarda su evidencia."""

import argparse
import json
import os
import platform
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory

from selenium import __version__ as selenium_version
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.edge.options import Options
from selenium.webdriver.support import expected_conditions as conditions
from selenium.webdriver.support.ui import WebDriverWait


ROOT = Path(__file__).resolve().parents[2]
RUNTIME = ROOT / "data" / "ev4-testing"
REPORTS = ROOT / "docs" / "ev4-testing"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=18765)
    parser.add_argument("--visible", action="store_true", help="Muestra la ventana de Edge.")
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("El puerto debe estar entre 1 y 65535.")

    RUNTIME.mkdir(parents=True, exist_ok=True)
    os.environ["SE_CACHE_PATH"] = str(RUNTIME / "selenium-cache")
    os.environ["SE_AVOID_STATS"] = "true"
    os.environ["SE_AVOID_BROWSER_DOWNLOAD"] = "true"
    os.environ["SE_SKIP_DRIVER_IN_PATH"] = "true"

    started_at = datetime.now(timezone.utc)
    run_id = started_at.strftime("%Y%m%dT%H%M%S%fZ")
    url = f"http://127.0.0.1:{args.port}/login/"
    result = {
        "case": "SMOKE-LOGIN",
        "started_at_utc": started_at.isoformat(),
        "url": url,
        "python": platform.python_version(),
        "selenium": selenium_version,
        "headless": not args.visible,
        "status": "failed",
    }
    screenshot = REPORTS / "evidencias" / f"smoke-login-{run_id}.png"
    report = REPORTS / "resultados" / f"smoke-login-{run_id}.json"

    try:
        with TemporaryDirectory(prefix="edge-", dir=RUNTIME, ignore_cleanup_errors=True) as profile:
            options = Options()
            if not args.visible:
                options.add_argument("--headless=new")
            options.add_argument("--window-size=1440,1000")
            options.add_argument(f"--user-data-dir={profile}")
            options.add_argument("--no-first-run")
            options.add_argument("--disable-background-networking")

            with webdriver.Edge(options=options) as browser:
                capabilities = browser.capabilities
                result["edge"] = capabilities["browserVersion"]
                result["edgedriver"] = capabilities.get("msedge", {}).get("msedgedriverVersion")
                browser.set_page_load_timeout(25)
                browser.execute_cdp_cmd("Network.enable", {})
                browser.execute_cdp_cmd("Network.setBlockedURLs", {"urls": ["https://*"]})
                browser.get(url)

                wait = WebDriverWait(browser, 10)
                heading = wait.until(conditions.visibility_of_element_located((By.CSS_SELECTOR, "h1.auth-title")))
                for selector in ("#loginForm", "#id_username", "#id_password", "#loginBtn"):
                    wait.until(conditions.visibility_of_element_located((By.CSS_SELECTOR, selector)))

                status_code = browser.execute_script(
                    "return performance.getEntriesByType('navigation')[0]?.responseStatus;"
                )
                result.update(http_status=status_code, title=browser.title, heading=heading.text)
                if browser.current_url != url or status_code != 200 or heading.text != "Iniciar sesión":
                    raise RuntimeError("La respuesta de Edge no coincide con la página de login esperada.")

                screenshot.parent.mkdir(parents=True, exist_ok=True)
                if not browser.save_screenshot(str(screenshot)):
                    raise RuntimeError("Edge no pudo guardar la captura.")
                result["screenshot"] = screenshot.relative_to(ROOT).as_posix()
        result["status"] = "passed"
    except Exception as error:
        result["error"] = f"{type(error).__name__}: {error}"
    finally:
        report.parent.mkdir(parents=True, exist_ok=True)
        report.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"{result['status'].upper()} {report.relative_to(ROOT).as_posix()}")
        if "error" in result:
            print(result["error"])

    return 0 if result["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
