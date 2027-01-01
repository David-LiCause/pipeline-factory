"""Runs a pipeline's dbt project."""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
from pathlib import Path
from unittest import mock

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


def manifest(project: Path, target: str = "dev") -> dict:
    """Everything dbt knows about a project: models, tests, and what each one reads.

    Never connects to BigQuery. Runs dbt in this process, because starting it takes seconds.
    """
    from dbt.cli.main import dbtRunner  # slow to import, and a normal run doesn't need it

    options = ["--project-dir", str(project), "--profiles-dir", str(ROOT / "shared/transform")]
    options += ["--target", target]
    settings = {"GCP_PROJECT_ID": "not-used", "GCP_SERVICE_ACCOUNT": "not-used"}
    with tempfile.TemporaryDirectory() as output, mock.patch.dict(os.environ, settings):
        commands = [["parse", "--target-path", output]]
        if not (project / "dbt_packages").exists():
            commands.insert(0, ["deps"])
        for command in commands:
            quiet = ["--quiet", "--log-level-file", "none", "--log-path", output]
            result = dbtRunner().invoke([*quiet, *command, *options])
            if not result.success:
                raise RuntimeError(f"dbt {command[0]} failed: {result.exception}")
        return json.loads((Path(output) / "manifest.json").read_text())
