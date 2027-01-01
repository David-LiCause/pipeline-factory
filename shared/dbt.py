"""Runs a pipeline's dbt project."""

from __future__ import annotations

import subprocess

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
