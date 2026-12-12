"""Ejecuta y registra la caja blanca EV4 o la regresión global de Django."""

import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter

import coverage

from casos_ev4 import MATRIX, SECURITY_MATRIX


ROOT = Path(__file__).resolve().parents[2]
RUNTIME = ROOT / "data" / "ev4-testing"
DOCS = ROOT / "docs" / "ev4-testing"
SOURCE = ["portal", "operaciones", "sgr_core", "config"]


def output_path(target):
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    name = f"{target}-{stamp}"
    runtime, evidence = RUNTIME / name, DOCS / "resultados" / name
    for path in (runtime, evidence, runtime / "tmp", runtime / "media", runtime / "staticfiles"):
        path.mkdir(parents=True, exist_ok=True)
    return runtime, evidence


def coverage_for(collector, runtime, case_id, functions):
    scratch = runtime / "cobertura-contexto.json"
    collector.json_report(outfile=str(scratch), contexts=[rf"(?:^|,){case_id}(?:,|$)"])
    files = json.loads(scratch.read_text(encoding="utf-8"))["files"]
    measured = {}
    for relative, names in functions.items():
        key = next(key for key in files if key.replace("\\", "/").endswith(relative))
        for name in names:
            measured[f"{relative}::{name}"] = files[key]["functions"][name]
    return measured


def stats(summary):
    lines, branches = summary["num_statements"], summary["num_branches"]
    return {
        "covered_lines": summary["covered_lines"], "num_statements": lines,
        "covered_branches": summary["covered_branches"], "num_branches": branches,
        "line_percent": round(100 * summary["covered_lines"] / lines, 2) if lines else None,
        "branch_percent": round(100 * summary["covered_branches"] / branches, 2) if branches else None,
    }


def selected_application_coverage(cases):
    contexts_by_function = {}
    for case in cases.values():
        for name, measurement in case["coverage"].items():
            if not name.startswith("django/"):
                contexts_by_function.setdefault(name, []).append(measurement)
    totals = dict(covered_lines=0, num_statements=0, covered_branches=0, num_branches=0)
    for measurements in contexts_by_function.values():
        first = measurements[0]
        uncovered_lines = set.intersection(*(set(row["missing_lines"]) for row in measurements))
        uncovered_arcs = set.intersection(*(set(map(tuple, row["missing_branches"])) for row in measurements))
        totals["num_statements"] += first["num_statements"]
        totals["num_branches"] += first["num_branches"]
        totals["covered_lines"] += first["num_statements"] - len(uncovered_lines)
        totals["covered_branches"] += first["num_branches"] - len(uncovered_arcs)
    return {"functions": len(contexts_by_function), **stats(totals)}


def exercise(collector, labels, runtime):
    import django
    from django.test import override_settings
    from django.test.runner import DiscoverRunner

    results = {}

    class RecordedResult(unittest.TextTestResult):
        def startTest(self, test):
            self.started = perf_counter()
            case_ids = labels.get(test.id())
            if case_ids:
                collector.switch_context(",".join(case_ids))
            super().startTest(test)

        def stopTest(self, test):
            failures = [message for item, message in (*self.failures, *self.errors)
                        if item == test or getattr(item, "test_case", None) is test]
            skipped = next((reason for item, reason in self.skipped if item == test), None)
            results[test.id()] = {
                "duration_seconds": round(perf_counter() - self.started, 4),
                "status": "Fallido" if failures else "Omitido" if skipped else "Aprobado",
                "errors": failures,
            }
            if skipped:
                results[test.id()]["skip_reason"] = skipped
            if labels.get(test.id()):
                collector.switch_context("preparación")
            super().stopTest(test)

    class Runner(DiscoverRunner):
        def get_resultclass(self):
            return RecordedResult

        def suite_result(self, suite, result, **kwargs):
            self.suite_counts = {
                "executed": result.testsRun, "failures": len(result.failures), "errors": len(result.errors),
                "skipped": len(result.skipped),
                "passed": sum(row["status"] == "Aprobado" for row in results.values()),
            }
            self.unittest_errors = [{"test": item.id(), "detail": detail}
                                    for item, detail in (*result.failures, *result.errors)]
            return super().suite_result(suite, result, **kwargs)

    django.setup()
    runner = Runner(verbosity=2, interactive=False)
    with override_settings(
        MEDIA_ROOT=runtime / "media", STATIC_ROOT=runtime / "staticfiles",
        PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"],
    ):
        errors = runner.run_tests(list(labels))
    return django.get_version(), results, runner.suite_counts, runner.unittest_errors, errors


def write_report(evidence, report):
    (evidence / "informe.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    counts = report["django_counts"]
    lines = [
        "# Resultados Django EV4", "", f"- Alcance: {report['scope']}.",
        f"- Inicio UTC: `{report['started_at_utc']}`.",
        f"- Commit del SGR: `{report['revision']}`.",
        f"- Duración con preparación y cierre de Django: **{report['duration_seconds']:.3f} s**.",
        f"- Django: {counts['executed']} ejecutadas, {counts['passed']} aprobadas, "
        f"{counts['failures']} fallos, {counts['errors']} errores y {counts['skipped']} omitidas.",
        "- [Sesión de Django](django.log) · [Resultado estructurado](informe.json).",
    ]
    for case, case_result in report.get("cases", {}).items():
        lines.extend(["", f"## {case} · {case_result['status']}", ""])
        for name, result in case_result["tests"].items():
            lines.append(f"- `{name}` · {result['status']} · {result['duration_seconds']} s")
        lines.extend(["", "| Función medida | Líneas | Ramas |", "| --- | ---: | ---: |"])
        for name, function in case_result["coverage"].items():
            lines.append(f"| `{name}` | {function['covered_lines']}/{function['num_statements']} | "
                         f"{branch_ratio(function)} |")
    if report.get("global_coverage"):
        totals = report["global_coverage"]
        lines.extend([
            "", "## Cobertura global de la aplicación", "",
            f"- Líneas: {totals['covered_lines']}/{totals['num_statements']} ({totals['line_percent']} %).",
            f"- Ramas: {branch_ratio(totals)} ({totals['branch_percent']} %).",
            "- [Cobertura global por archivo](cobertura-global.json).",
        ])
    if report.get("selected_application_coverage"):
        totals = report["selected_application_coverage"]
        lines.extend([
            "", "## Cobertura de funciones seleccionadas del SGR", "",
            f"- Funciones únicas: {totals['functions']}.",
            f"- Líneas: {totals['covered_lines']}/{totals['num_statements']} ({totals['line_percent']} %).",
            f"- Ramas: {branch_ratio(totals)} ({totals['branch_percent']} %).",
            "- El middleware de Django se informa por separado dentro de CB-09.",
        ])
    if report["errors"]:
        lines.extend(["", "## Errores y fallos", "",
                      *(f"- `{error['test']}` · {error['detail'].strip().splitlines()[-1]}" for error in report["errors"])])
    (evidence / "informe.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def branch_ratio(function):
    if not function["num_branches"]:
        return "Sin ramas"
    return f"{function['covered_branches']}/{function['num_branches']}"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    selection = parser.add_mutually_exclusive_group()
    cases = {**MATRIX, **SECURITY_MATRIX}
    selection.add_argument("--case", action="append", choices=cases)
    selection.add_argument("--seguridad", action="store_true", help="Ejecuta los casos adicionales de Django.")
    selection.add_argument("--regresion", action="store_true", help="Ejecuta toda la suite Django en este proceso.")
    args = parser.parse_args()
    selected = [] if args.regresion else list(dict.fromkeys(args.case or (SECURITY_MATRIX if args.seguridad else MATRIX)))
    labels = {}
    for case in selected:
        for label in cases[case][0]:
            labels.setdefault(f"portal.tests.{label}", []).append(case)

    sys.path.insert(0, str(ROOT))
    os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings_testing"
    group = "regresion-django" if args.regresion else "seguridad-django" if args.seguridad else "caja-blanca"
    runtime, evidence = output_path(group)
    tempfile.tempdir = str(runtime / "tmp")
    source = SOURCE if args.regresion else [*SOURCE, "django.middleware.csrf"]
    collector = coverage.Coverage(
        branch=True, source=source, config_file=False, data_file=str(runtime / ".coverage"),
        omit=["*/migrations/*", "*/tests/*", "*/config/settings_testing.py"],
    )
    started = datetime.now(timezone.utc).isoformat()
    timer = perf_counter()
    print(f"Ejecutando Django. Registro en {evidence.relative_to(ROOT).as_posix()}/django.log", flush=True)
    collector.start()
    try:
        with (evidence / "django.log").open("w", encoding="utf-8") as log, redirect_stdout(log), redirect_stderr(log):
            django_version, results, counts, errors, failures = exercise(collector, labels, runtime)
    finally:
        collector.stop()
        collector.save()
    elapsed = round(perf_counter() - timer, 3)

    report = {
        "scope": {"regresion-django": "regresión global", "seguridad-django": "seguridad local",
                  "caja-blanca": "caja blanca focal EV4"}[group],
        "started_at_utc": started, "duration_seconds": elapsed,
        "revision": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        "initial_plan_sha256": hashlib.sha256((DOCS / "plan-de-pruebas-inicial.md").read_bytes()).hexdigest(),
        "versions": {"python": sys.version.split()[0], "django": django_version, "coverage": coverage.__version__},
        "django_counts": counts, "errors": errors,
    }
    if args.regresion:
        global_report = evidence / "cobertura-global.json"
        collector.json_report(outfile=str(global_report))
        report["global_coverage"] = stats(json.loads(global_report.read_text(encoding="utf-8"))["totals"])
    else:
        report["cases"] = {}
        for case in selected:
            methods = {name: results.get(name, {"status": "Bloqueado", "duration_seconds": None, "errors": []})
                       for name, group in labels.items() if case in group}
            statuses = {row["status"] for row in methods.values()}
            status = "Fallido" if "Fallido" in statuses else "Aprobado" if statuses == {"Aprobado"} else "Bloqueado"
            measurements = coverage_for(collector, runtime, case, cases[case][1])
            report["cases"][case] = {
                "status": status, "tests": methods,
                "duration_seconds": round(sum(row["duration_seconds"] or 0 for row in methods.values()), 4),
                "coverage": {name: {
                    **stats(result["summary"]), "missing_lines": result["missing_lines"],
                    "missing_branches": result["missing_branches"],
                } for name, result in measurements.items()},
            }
        report["selected_application_coverage"] = selected_application_coverage(report["cases"])
    write_report(evidence, report)
    print(f"Informe: {evidence.relative_to(ROOT).as_posix()}/informe.md")
    print(counts)
    return 1 if failures or any(case["status"] != "Aprobado" for case in report.get("cases", {}).values()) else 0


if __name__ == "__main__":
    raise SystemExit(main())
