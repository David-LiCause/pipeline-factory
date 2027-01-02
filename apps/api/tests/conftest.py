"""A local file with the same tables as the metrics database in Supabase."""

import re
import sqlite3
from datetime import UTC, datetime, timedelta

import pytest
from pipeline_factory_api.database import URL_VAR
from pipeline_factory_api.routes import metrics as route

from shared.settings import ROOT

START = datetime(2027, 1, 1, tzinfo=UTC)


class Results:
    """Saves results as shared/results.py does, with the migration's own columns and checks."""

    def __init__(self, file):
        self.url = f"sqlite:///{file}"
        self.db = sqlite3.connect(file)
        (migration,) = (ROOT / "apps/supabase/migrations").glob("*_create_metrics.sql")
        tables = re.findall(r"^create table .*?^\);", migration.read_text(), re.M | re.S)
        assert len(tables) == 2
        for table in tables:  # SQLite has no schemas inside a file
            self.db.execute(table.replace("metrics.", ""))

    def add(self, table: str, row: dict) -> None:
        names = ", ".join(f":{name}" for name in row)
        self.db.execute(f"insert into {table} ({', '.join(row)}) values ({names})", row)
        self.db.commit()

    def run(self, type, github_run=1, *, attempt=1, hours=0, pipeline="cms_medicare_ncd", **given):
        """One step of a GitHub run, which passed in dev at no cost unless told otherwise."""
        started = START + timedelta(days=github_run, hours=hours)
        row = {
            "id": f"{github_run}-{attempt}-{pipeline}-{type}",
            "pipeline": pipeline,
            "type": type,
            "env": None if type == "tests" else "dev",
            "branch": "main",
            "commit_sha": "abc",
            "status": "passed",
            "started_at": started.isoformat(),
            "actions_url": f"https://github.com/o/r/actions/runs/{github_run}",
            "cost_usd": None if type == "tests" else 0.0,
        } | given
        self.add("runs", row)
        return row["id"]

    def coverage(self, github_run=1, **given):
        """A run of the tests that measured something."""
        columns = ("lines_covered", "lines_total", "tests_passed", "tests_failed")
        models = ("models_total", "models_tested", "keys_tested")
        counts = dict.fromkeys(columns, 0) | dict.fromkeys(models)
        row = {"run_id": self.run("tests", github_run), **counts, **given}
        self.add("coverage", row)


@pytest.fixture(autouse=True)
def no_real_database(monkeypatch):
    monkeypatch.delenv(URL_VAR, raising=False)


@pytest.fixture(autouse=True)
def nothing_kept():
    """Each test starts without the results that the API kept in another one."""
    route.kept.clear()


@pytest.fixture
def results(tmp_path, monkeypatch):
    saved = Results(tmp_path / "results.db")
    monkeypatch.setenv(URL_VAR, saved.url)
    yield saved
    saved.db.close()
