"""The app itself: its health route, and what it needs to start."""

import os
import subprocess
import sys

from fastapi.testclient import TestClient
from pipeline_factory_api.main import app

from shared.settings import ROOT


def test_health():
    assert TestClient(app).get("/api/health").json() == {"status": "ok"}


def test_it_runs_without_the_packages_that_pipelines_need():
    """Nor the database package, which only the results tabs need.

    In a new process, because the tests in this one have already loaded them.
    """
    script = """
import sys
for name in ("dlt", "dbt", "google", "psycopg", "psycopg2", "dotenv", "pandas", "yaml"):
    sys.modules[name] = None  # so importing it fails
from pipeline_factory_api.routes.pipelines import get_pipeline, list_pipelines
from pipeline_factory_api.main import app
for pipeline in list_pipelines():
    print(get_pipeline(pipeline.name).name)
"""
    result = subprocess.run(
        [sys.executable, "-c", script],
        cwd=ROOT,
        # Nothing else from this environment, so it can't rely on a login or setting either.
        env={"PATH": os.environ["PATH"], "PYTHONPATH": f"{ROOT}:{ROOT / 'apps/api/src'}"},
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.split()
