"""What a pipeline costs to run and how much of it is tested, as a table for the pull request.

uv run python -m shared.metrics <pipeline>    after a dev run, on the same machine
uv run python -m shared.metrics shared        test coverage of the shared code only
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import tempfile
from collections.abc import Iterable
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv

from shared import dbt
from shared import run as command_line
from shared.clients import bigquery
from shared.settings import ROOT, Run

# Cost per run only covers BigQuery queries. If pipelines start using Cloud Run, add its cost here,
# and update the notes in .github/pull_request_template.md and standards/docs/testing.md.
PRICE_PER_TIB = 6.25  # USD, BigQuery's list price. The free 1 TiB a month isn't taken off.


def billed_bytes(run: Run, started: datetime, finished: datetime) -> int:
    """What BigQuery billed for this pipeline's own queries in a time window.

    Lists this login's jobs, because neither dlt nor dbt reports the cost of every query it makes.
    """
    dataset = re.compile(rf"(?<!\w){run.dataset}(_staging)?(?!\w)")
    jobs = bigquery.client().list_jobs(min_creation_time=started, max_creation_time=finished)
    return sum(
        job.total_bytes_billed or 0
        for job in jobs
        if job.job_type == "query" and dataset.search(job.query)
    )


def usd(size: int) -> str:
    cost = size / 1024**4 * PRICE_PER_TIB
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


def python_coverage(tests: str, code: Iterable[str]) -> str:
    """Lines run by the tests, out of all lines. Files named in pyproject.toml are left out."""
    with tempfile.TemporaryDirectory() as folder:
        report = Path(folder) / "coverage.json"
        result = subprocess.run(
            [
                *["pytest", "-q", tests, f"--cov-report=json:{report}"],
                *(f"--cov={path}" for path in code),
            ],
            cwd=ROOT,
            env=os.environ | {"COVERAGE_FILE": f"{folder}/data"},
            capture_output=True,
            text=True,
        )
        if result.returncode:
            raise SystemExit(f"The tests in {tests} failed:\n{result.stdout}{result.stderr}")
        total = json.loads(report.read_text())["totals"]
    return f"{total['percent_covered']:.0f}% of {total['num_statements']} lines"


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


def table(rows: dict[str, str]) -> str:
    """Markdown for the pull request. AI fills in Before and Target."""
    lines = ["| | Result | Before | Target |", "| --- | --- | --- | --- |"]
    lines += [f"| **{label}** | {value} | | |" for label, value in rows.items()]
    return "\n".join(lines)


def metrics(name: str) -> dict[str, str]:
    if name == "shared":
        return {"Python coverage": python_coverage("shared/tests", ["shared"])}
    folder = f"pipelines/{name}"
    steps = [step for step in command_line.STEPS if command_line.has_step(name, step)]
    code = [f"{folder}/{step}" for step in steps if step != "transform"]
    rows = {"Cost per run": cost(name)}
    rows["Python coverage"] = python_coverage(f"{folder}/tests", code) if code else "No code yet"
    if "transform" in steps:
        manifest = dbt.manifest(ROOT / folder / "transform")
        models = built_models(manifest)
        rows["Models tested"] = f"{len(tested_models(manifest))} of {len(models)}"
        rows["Keys tested"] = f"{len(models_with_keys(manifest) & models.keys())} of {len(models)}"
    return rows


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m shared.metrics")
    parser.add_argument("name", help="a folder in pipelines/, or shared")
    name = parser.parse_args(argv).name
    names = [*command_line.pipeline_names(), "shared"]
    if name not in names:
        parser.error(f"no pipeline called {name!r}. Choose from: {', '.join(names)}")
    load_dotenv(ROOT / ".env")
    print(table(metrics(name)))


if __name__ == "__main__":
    main()
