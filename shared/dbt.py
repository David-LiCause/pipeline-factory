"""Runs a pipeline's dbt project."""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
from pathlib import Path

from shared.clients import bigquery
from shared.settings import ROOT, Run


def run(run: Run) -> None:
    """Install packages, check that the source data is fresh, then build and test every model."""
    # dbt creates a missing dataset too, but without the region check or the dev expiry.
    bigquery.ensure_datasets(run)
    dbt(run, "deps")
    dbt(run, "source", "freshness")
    options = ["--full-refresh"] if run.full else []
    if run.env == "prd":
        # Unit tests check the SQL against made-up rows, so they only belong before merging.
        options += ["--exclude-resource-type", "unit_test"]
    dbt(run, "build", *options)


def dbt(run: Run, *command: str) -> None:
    project = f"pipelines/{run.name}/transform"
    options = ["--project-dir", project, "--profiles-dir", "shared/transform", "--target", run.env]
    if subprocess.run(["dbt", *command, *options], cwd=ROOT).returncode:
        raise SystemExit(f"dbt {command[0]} failed for {run.name}")


def parse(project: Path, output: Path, target: str = "dev") -> subprocess.CompletedProcess:
    """Have dbt read a project without connecting to BigQuery. Writes manifest.json to `output`."""
    options = ["--project-dir", str(project), "--profiles-dir", str(ROOT / "shared/transform")]
    env = os.environ | {"GCP_PROJECT_ID": "not-used", "GCP_SERVICE_ACCOUNT": "not-used"}
    commands = [["parse", "--target", target, "--target-path", str(output)]]
    if not (project / "dbt_packages").exists():
        commands.insert(0, ["deps"])
    for command in commands:
        result = subprocess.run(
            ["dbt", "--log-path", str(output), *command, *options],
            env=env,
            capture_output=True,
            text=True,
        )
        if result.returncode:
            break
    return result


def manifest(project: Path) -> dict:
    """Everything dbt knows about a project: models, tests, and what each one reads."""
    with tempfile.TemporaryDirectory() as folder:
        result = parse(project, Path(folder))
        if result.returncode:
            raise RuntimeError(f"dbt couldn't read {project}:\n{result.stdout}")
        return json.loads((Path(folder) / "manifest.json").read_text())
