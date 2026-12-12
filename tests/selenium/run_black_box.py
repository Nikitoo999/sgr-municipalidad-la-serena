"""Ejecutor de caja negra EV4 con informes por ejecución."""

import argparse
import hashlib
import json
import os
import platform
import re
import subprocess
import sys
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter


ROOT = Path(__file__).resolve().parents[2]
DOCS = ROOT / "docs" / "ev4-testing"
RUNTIME = ROOT / "data" / "ev4-testing"
CASE_IDS = tuple(f"CN-{n:02d}" for n in range(1, 11))
ACTIVE_PLAN = DOCS / "plan-de-pruebas.md"
SECURITY_CASES = {
    "SEG-02": {
        "title": "Escape de texto en el detalle de atención",
        "requirement": "Anexo de fase 7: conservar un marcador HTML inerte como texto.",
        "expected": "El detalle muestra exactamente el texto y el DOM no contiene un nodo del marcador.",
        "security": "Integridad de presentación, OWASP A05.",
    },
}


def case_metadata():
    plan = ACTIVE_PLAN.read_text(encoding="utf-8")
    metadata = {}
    for match in re.finditer(r"(?ms)^### (CN-\d+) · (.+?)\n(.*?)(?=^### |^## |\Z)", plan):
        case_id, title, body = match.groups()
        fields = {}
        for label in ("Requerimiento asociado", "Resultado esperado", "Principio de seguridad relacionado"):
            fields[label] = re.search(rf"^- \*\*{label}:\*\* (.+)$", body, re.M).group(1)
        metadata[case_id] = dict(title=title, requirement=fields["Requerimiento asociado"],
                                 expected=fields["Resultado esperado"], security=fields["Principio de seguridad relacionado"])
    return metadata


@contextmanager
def record_case(run, case_id):
    from black_box_cases import EnvironmentBlocked
    from selenium.common.exceptions import WebDriverException

    started = perf_counter()
    record = {
        "id": case_id, **run["metadata"][case_id], "started_at_utc": datetime.now(timezone.utc).isoformat(),
        "stage": "preparación", "status": "Bloqueado", "inputs": {}, "observed": [], "screenshots": [],
    }
    run["records"].append(record)
    print(f"\n{case_id} · {record['title']}", flush=True)
    try:
        yield record
    except Exception as error:
        record["error"] = f"{type(error).__name__}: {error}"
        if isinstance(error, EnvironmentBlocked) or (record["stage"] == "preparación"
                                                       and isinstance(error, WebDriverException)):
            record.update(status="Bloqueado", classification="Entorno")
        elif record["stage"] == "preparación":
            record.update(status="Bloqueado", classification="Preparación del escenario")
        else:
            record["status"] = "Fallido"
            record.setdefault("classification", "Pendiente de diagnóstico")
        raise
    else:
        record["status"] = "Aprobado"
    finally:
        record["duration_seconds"] = round(perf_counter() - started, 3)
        print(f"  {record['status']} · {record['duration_seconds']:.3f} s", flush=True)


def report(run, selected, started, elapsed, revision, versions, runner_error):
    records = {row["id"]: row for row in run["records"]}
    for case_id in selected:
        if case_id not in records:
            records[case_id] = dict(
                id=case_id, **run["metadata"][case_id], status="Bloqueado", stage="preparación",
                classification="Entorno", duration_seconds=None, started_at_utc=None, inputs={},
                observed=["Django no llegó a iniciar el caso."], screenshots=[],
            )
    rows = [records[case_id] for case_id in selected]
    counts = {status: sum(row["status"] == status for row in rows)
              for status in ("Aprobado", "Fallido", "Bloqueado")}
    counts["Ejecutadas"] = counts["Aprobado"] + counts["Fallido"]
    findings = [row["finding"] for row in rows if "finding" in row]
    plan_hash = hashlib.sha256((DOCS / "plan-de-pruebas-inicial.md").read_bytes()).hexdigest()
    active_plan_hash = hashlib.sha256(ACTIVE_PLAN.read_bytes()).hexdigest()
    result = dict(started_at_utc=started.isoformat(), duration_seconds=round(elapsed, 3), revision=revision,
                  initial_plan_sha256=plan_hash, active_plan_sha256=active_plan_hash,
                  active_plan=ACTIVE_PLAN.relative_to(ROOT).as_posix(), versions=versions, counts=counts, cases=rows,
                  findings=findings, runner_error=runner_error, scope=run["scope"])
    if any(case.startswith("SEG-") for case in selected):
        annex = DOCS / "ampliacion-seguridad-fase7.md"
        result["security_annex_sha256"] = hashlib.sha256(annex.read_bytes()).hexdigest()
    destination = run["reports"]
    (destination / "informe.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    lines = [
        f"# {run['scope']} · EV4", "", f"Inicio UTC: `{result['started_at_utc']}`.",
        f"Revisión base: `{revision}`. Duración total: **{elapsed:.3f} s**.",
        f"Plan ejecutado: [plan vigente](../../{ACTIVE_PLAN.name}) · SHA-256 `{active_plan_hash}`.",
        f"Python {versions['python']}, Django {versions['django']} y Selenium {versions['selenium']}.",
        "La duración total incluye la preparación y el cierre de la suite Django.",
        "", " | ".join(f"{name}: **{count}**" for name, count in counts.items()), "",
        "| ID | Caso | Estado | Duración | Seguridad |",
        "| --- | --- | --- | ---: | --- |",
    ]
    for row in rows:
        duration = row["duration_seconds"]
        lines.append(f"| {row['id']} | {row['title']} | {row['status']} | "
                     f"{'—' if duration is None else f'{duration:.3f} s'} | {row['security']} |")
    for row in rows:
        lines.extend([
            "", f"## {row['id']} · {row['title']}", "",
            f"- Requerimiento: {row['requirement']}",
            f"- Inicio UTC: `{row['started_at_utc'] or 'No inició'}`.",
            f"- Entrada registrada: `{json.dumps(row['inputs'], ensure_ascii=False)}`.",
            f"- Esperado: {row['expected']}",
            f"- Estado: **{row['status']}**.",
        ])
        if row.get("edge"):
            lines.append(f"- Navegador: Edge {row['edge']}, WebDriver {row['edgedriver']}.")
        lines.extend(f"- Observado: {item}" for item in row["observed"])
        if row.get("measurements"):
            lines.append(f"- Medidas CSS: `{json.dumps(row['measurements'], ensure_ascii=False)}`.")
        if row.get("classification"):
            lines.append(f"- Clasificación: {row['classification']}.")
        if row.get("error"):
            first_line = row["error"].splitlines()[0]
            lines.append(f"- Detalle: {first_line}")
        if row["screenshots"]:
            refs = []
            for screenshot in row["screenshots"]:
                path = Path(screenshot)
                refs.append(f"[{path.stem}](../../evidencias/{path.parent.name}/{path.name})")
            lines.append("- Capturas: " + " · ".join(refs) + ".")
        else:
            lines.append("- Captura: no se obtuvo una captura en este intento.")
    if findings:
        lines.extend(["", "## Hallazgos funcionales", ""])
        for finding in findings:
            lines.extend([
                f"### {finding['id']} · {finding['title']}", "",
                f"- Severidad: {finding['severity']}.",
                f"- Impacto: {finding['impact']}",
                f"- Interpretación: {finding['interpretation']}",
                "- Archivos relacionados: " + ", ".join(f"`{file}`" for file in finding["affected_files"]) + ".",
                "",
            ])
            lines.extend(f"{index}. {step}" for index, step in enumerate(finding["reproduction"], start=1))
    if runner_error:
        lines.extend(["", "## Incidencia del ejecutor", "", runner_error])
    (destination / "informe.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--case", action="append", choices=(*CASE_IDS, *SECURITY_CASES),
                           help="Puede indicarse varias veces.")
    selection.add_argument("--regresion-metas", action="store_true", help="Verifica las cuatro correcciones de metas.")
    parser.add_argument("--visible", action="store_true", help="Muestra la ventana de Edge.")
    args = parser.parse_args()
    sys.path.insert(0, str(ROOT))
    os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings_testing"
    os.environ["SE_CACHE_PATH"] = str(RUNTIME / "selenium-cache")
    os.environ["SE_AVOID_STATS"] = "true"
    os.environ["SE_AVOID_BROWSER_DOWNLOAD"] = "true"
    os.environ["SE_SKIP_DRIVER_IN_PATH"] = "true"
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")

    started = datetime.now(timezone.utc)
    timer = perf_counter()
    prefix = "regresion-metas" if args.regresion_metas else "caja-negra"
    run_id = started.strftime(f"{prefix}-%Y%m%dT%H%M%S%fZ")
    run = {
        "root": ROOT, "visible": args.visible, "records": [],
        "scope": "Regresión de metas y tableros" if args.regresion_metas else "Caja negra",
        "runtime": RUNTIME / run_id, "screens": DOCS / "evidencias" / run_id,
        "reports": DOCS / "resultados" / run_id,
    }
    for name in ("runtime", "screens", "reports"):
        run[name].mkdir(parents=True, exist_ok=False)
    (RUNTIME / "staticfiles").mkdir(exist_ok=True)

    import django
    import selenium
    from django.test.runner import DiscoverRunner

    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    versions = dict(python=platform.python_version(), django=django.get_version(), selenium=selenium.__version__)
    runner_error = None
    failures = 1
    metadata = {**case_metadata(), **SECURITY_CASES}
    selected = list(dict.fromkeys(args.case or CASE_IDS))
    try:
        django.setup()
        from black_box_cases import BlackBoxTests
        if args.regresion_metas:
            from dashboard_regressions import DASHBOARD_CASES

            metadata, selected = DASHBOARD_CASES, list(DASHBOARD_CASES)
        run["metadata"] = metadata
        BlackBoxTests.run_data = run
        labels = [f"black_box_cases.BlackBoxTests.test_{case_id.lower().replace('-', '_')}" for case_id in selected]
        failures = DiscoverRunner(verbosity=2, interactive=False).run_tests(labels)
    except Exception as error:
        run["metadata"] = metadata
        runner_error = f"{type(error).__name__}: {error}"
        print(runner_error, file=sys.stderr)
    counts = report(run, selected, started, perf_counter() - timer, revision, versions, runner_error)
    print(f"Informe: {run['reports'].relative_to(ROOT).as_posix()}/informe.md")
    print(counts)
    return 1 if failures or counts["Bloqueado"] or counts["Fallido"] else 0


if __name__ == "__main__":
    sys.modules["run_black_box"] = sys.modules[__name__]
    raise SystemExit(main())
