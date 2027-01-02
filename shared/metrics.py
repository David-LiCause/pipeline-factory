"""What a pipeline costs to run and how much of it is tested, as a table for the pull request.

uv run python -m shared.metrics <pipeline>    after a dev run, on the same machine
uv run python -m shared.metrics shared        test coverage of the shared code only
uv run python -m shared.metrics --save        save every pipeline's test coverage, on GitHub
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import tempfile
import time
import xml.etree.ElementTree as ET
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from dotenv import load_dotenv

from shared import dbt, results
from shared import run as command_line
from shared.results import billed_bytes, cost_usd
from shared.settings import ROOT, Run


@dataclass(frozen=True)
class Tests:
    """What a pipeline's Python tests found."""

    lines_covered: int
    lines_total: int
    passed: int
    failed: int  # includes tests that crashed
    problem: str = ""  # pytest's output, if any failed


@dataclass(frozen=True)
class Models:
    """How many of a dbt project's own models and snapshots are tested."""

    total: int
    tested: int
    with_keys: int


def usd(size: int) -> str:
    cost = cost_usd(size)
    return "$0" if not size else "under $0.0001" if cost < 0.0001 else f"${cost:.4f}"


def cost(name: str) -> str:
    """The cost of each step's last dev run on this machine."""
    record = command_line.last_runs(name)
    if not record:
        return "Not run"
    sizes, notes = [], []
    for step in command_line.STEPS:
        if step not in record:
            if command_line.has_step(name, step):
                notes.append(f"{step} not run")
            continue
        last = record[step]
        started, finished = (datetime.fromisoformat(last[key]) for key in ("started", "finished"))
        size = billed_bytes(Run(name), started, finished)
        sizes.append(size)
        kind = "full" if last["full"] else "normal"
        notes.append(f"{step} {usd(size)}, {size / 1024**2:,.0f} MiB, {kind} run {started:%b %-d}")
    return f"{usd(sum(sizes))} ({'; '.join(notes)})"


def run_tests(tests: str, code: Iterable[str]) -> Tests:
    """Run a folder of tests, and count them and the lines they run.

    Files named in pyproject.toml are left out of the lines.
    """
    with tempfile.TemporaryDirectory() as folder:
        report, junit = Path(folder) / "coverage.json", Path(folder) / "tests.xml"
        result = subprocess.run(
            [
                *["pytest", "-q", tests, f"--cov-report=json:{report}", f"--junitxml={junit}"],
                *(f"--cov={path}" for path in code),
            ],
            cwd=ROOT,
            env=os.environ | {"COVERAGE_FILE": f"{folder}/data"},
            capture_output=True,
            text=True,
        )
        problem = ""
        if result.returncode:
            problem = f"The tests in {tests} failed:\n{result.stdout}{result.stderr}"
        if result.returncode not in (0, 1):  # 1 is a failed test. Anything else didn't finish.
            raise SystemExit(problem)
        lines = json.loads(report.read_text())["totals"]
        suites = [suite.attrib for suite in ET.parse(junit).iter("testsuite")]
    ran, failures, errors, skipped = (
        sum(int(suite[key]) for suite in suites)
        for key in ("tests", "failures", "errors", "skipped")
    )
    failed = failures + errors
    return Tests(
        lines_covered=lines["covered_lines"],
        lines_total=lines["num_statements"],
        passed=ran - failed - skipped,
        failed=failed,
        problem=problem,
    )


def python_coverage(tests: str, code: Iterable[str]) -> str:
    """Lines run by the tests, out of all lines."""
    found = run_tests(tests, code)
    if found.problem:
        raise SystemExit(found.problem)
    percent = 100 * found.lines_covered / found.lines_total if found.lines_total else 100
    return f"{percent:.0f}% of {found.lines_total} lines"


def built_models(manifest: dict) -> dict[str, dict]:
    """The project's own models and snapshots, by dbt's ID."""
    return {
        key: node
        for key, node in manifest["nodes"].items()
        if node["resource_type"] in ("model", "snapshot")
        and node["package_name"] == manifest["metadata"]["project_name"]
    }


def tested_models(manifest: dict) -> set[str]:
    """Models with at least one data test or unit test."""
    found = {test["depends_on"]["nodes"][0] for test in manifest["unit_tests"].values()}
    for node in manifest["nodes"].values():
        if node["resource_type"] == "test":
            attached = node.get("attached_node")
            found.update([attached] if attached else node["depends_on"]["nodes"])
    return found & built_models(manifest).keys()


def models_with_keys(manifest: dict) -> set[str]:
    """Models with a column, or a set of columns, tested as unique and not null.

    A test that only warns, or that skips some rows, doesn't count.
    """
    unique: list[tuple[str, set[str]]] = []
    not_null: set[tuple[str, str]] = set()
    for node in manifest["nodes"].values():
        test = node.get("test_metadata")
        if not test:
            continue
        config = node["config"]
        if config.get("where") or config["severity"].lower() != "error":
            continue
        model, column = node["attached_node"], node["column_name"]
        if test["name"] == "unique":
            unique.append((model, {column}))
        elif test["name"] == "unique_combination_of_columns":
            unique.append((model, set(test["kwargs"]["combination_of_columns"])))
        elif test["name"] == "not_null":
            not_null.add((model, column))
    return {model for model, key in unique if all((model, column) in not_null for column in key)}


def count_models(name: str) -> Models:
    manifest = dbt.manifest(ROOT / f"pipelines/{name}/transform")
    models = built_models(manifest)
    return Models(
        total=len(models),
        tested=len(tested_models(manifest)),
        with_keys=len(models_with_keys(manifest) & models.keys()),
    )


def steps_of(name: str) -> list[str]:
    return [step for step in command_line.STEPS if command_line.has_step(name, step)]


def python_code(name: str) -> list[str]:
    """The folders that Python coverage is measured on. A transform is SQL."""
    return [f"pipelines/{name}/{step}" for step in steps_of(name) if step != "transform"]


def table(rows: dict[str, str]) -> str:
    """Markdown for the pull request. AI fills in Before and Target."""
    lines = ["| | Result | Before | Target |", "| --- | --- | --- | --- |"]
    lines += [f"| **{label}** | {value} | | |" for label, value in rows.items()]
    return "\n".join(lines)


def metrics(name: str) -> dict[str, str]:
    if name == "shared":
        return {"Python coverage": python_coverage("shared/tests", ["shared"])}
    code = python_code(name)
    rows = {"Cost per run": cost(name)}
    rows["Python coverage"] = (
        python_coverage(f"pipelines/{name}/tests", code) if code else "No code yet"
    )
    if "transform" in steps_of(name):
        models = count_models(name)
        rows["Models tested"] = f"{models.tested} of {models.total}"
        rows["Keys tested"] = f"{models.with_keys} of {models.total}"
    return rows


def coverage_row(name: str, tests: Tests) -> dict:
    """A row for metrics.coverage, except its run. Without a transform, models are left empty."""
    models = count_models(name) if "transform" in steps_of(name) else None
    return {
        "lines_covered": tests.lines_covered,
        "lines_total": tests.lines_total,
        "tests_passed": tests.passed,
        "tests_failed": tests.failed,
        "models_total": models and models.total,
        "models_tested": models and models.tested,
        "keys_tested": models and models.with_keys,
    }


def save_coverage(name: str, login: str) -> bool:
    """Measure one pipeline and save it, even if its tests fail. Whether all of that worked."""
    if not steps_of(name):
        print(f"{name}: no code yet, so nothing to save", flush=True)
        return True
    clock, started = time.monotonic(), datetime.now(UTC)
    coverage, problem = None, ""
    try:
        code = python_code(name)
        tests = run_tests(f"pipelines/{name}/tests", code) if code else Tests(0, 0, 0, 0)
        problem = tests.problem
        coverage = coverage_row(name, tests)
    except (Exception, SystemExit) as error:  # one pipeline's problem shouldn't stop the others
        problem = problem or str(error) or type(error).__name__
    if problem:
        print(problem, flush=True)
    seconds = time.monotonic() - clock
    row = results.run_row(
        name, "tests", env=None, passed=not problem, started=started, seconds=seconds
    )
    try:
        results.save(login, row, coverage)
    except results.NotSaved as error:
        print(f"{name}: could not save its test coverage ({error})", flush=True)
        return False
    print(f"{name}: saved its test coverage", flush=True)
    return not problem


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m shared.metrics")
    parser.add_argument("name", nargs="?", help="a folder in pipelines/, or shared")
    parser.add_argument(
        "--save", action="store_true", help="save test coverage for the web app, of all by default"
    )
    args = parser.parse_args(argv)
    names = command_line.pipeline_names() + ([] if args.save else ["shared"])
    if not args.name and not args.save:
        parser.error("the following arguments are required: name")
    if args.name and args.name not in names:
        parser.error(f"no pipeline called {args.name!r}. Choose from: {', '.join(names)}")
    load_dotenv(ROOT / ".env")
    if not args.save:
        print(table(metrics(args.name)))
        return
    login = results.take_login()
    if not login:
        raise SystemExit(f"{results.LOGIN} is not set, so there's nowhere to save to.")
    saved = [save_coverage(name, login) for name in ([args.name] if args.name else names)]
    if not all(saved):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
