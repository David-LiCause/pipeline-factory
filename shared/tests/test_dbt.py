import subprocess
from types import SimpleNamespace

import pytest

from shared import dbt
from shared.clients import bigquery
from shared.settings import Run


@pytest.fixture
def calls(monkeypatch):
    """Everything the step does, in order. Set `calls.failing` to make one dbt command fail."""
    calls = SimpleNamespace(made=[], failing=None)

    def fake(command, cwd):
        calls.made.append(" ".join(command))
        return SimpleNamespace(returncode=int(command[1] == calls.failing))

    monkeypatch.setattr(subprocess, "run", fake)
    monkeypatch.setattr(bigquery, "ensure_datasets", lambda run: calls.made.append(run.dataset))
    return calls


def test_the_dataset_comes_first_then_every_dbt_command(calls):
    dbt.run(Run("trials"))
    options = (
        "--project-dir pipelines/trials/transform --profiles-dir shared/transform --target dev"
    )
    assert calls.made == [
        "trials__dev",
        f"dbt deps {options}",
        f"dbt source freshness {options}",
        f"dbt build {options}",
    ]


def test_full_rebuilds_everything(calls):
    dbt.run(Run("trials", full=True))
    assert calls.made[-1].startswith("dbt build --full-refresh --project-dir")


def test_prd_skips_unit_tests(calls):
    dbt.run(Run("trials", env="prd"))
    assert calls.made[-1].startswith("dbt build --exclude-resource-type unit_test ")
    assert calls.made[-1].endswith("--target prd")


def test_a_failed_command_stops_the_step(calls):
    calls.failing = "source"
    with pytest.raises(SystemExit, match="dbt source failed for trials"):
        dbt.run(Run("trials"))
    assert not any("build" in call for call in calls.made)
