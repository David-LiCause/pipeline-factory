import importlib
from types import SimpleNamespace

import pytest

from shared import dbt
from shared import run as command_line
from shared.settings import Run


@pytest.fixture
def steps(tmp_path, monkeypatch):
    """Two made-up pipelines, and a list of every step that runs."""
    files = ["both/__init__.py", "both/ingest/__init__.py", "both/transform/dbt_project.yml"]
    files += ["both/export/__init__.py", "no_export/__init__.py", "no_export/ingest/__init__.py"]
    files += ["no_export/transform/dbt_project.yml", "no_export/export/__pycache__/old.pyc"]
    for file in files:
        (tmp_path / file).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / file).touch()
    monkeypatch.setattr(command_line, "PIPELINES", tmp_path)

    ran = []
    monkeypatch.setattr(dbt, "run", lambda run: ran.append(("transform", run)))
    monkeypatch.setattr(
        importlib,
        "import_module",
        lambda name: SimpleNamespace(run=lambda run: ran.append((name.split(".")[-1], run))),
    )
    return ran


@pytest.mark.parametrize(
    ("name", "expected"),
    [("both", ["ingest", "transform", "export"]), ("no_export", ["ingest", "transform"])],
)
def test_pipeline_runs_the_steps_in_order(steps, name, expected):
    command_line.main(["pipeline", name, "--full"])
    assert steps == [(step, Run(name, full=True)) for step in expected]


def test_a_failure_stops_the_steps_after_it(steps, monkeypatch):
    def fail(run):
        raise RuntimeError("dbt failed")

    monkeypatch.setattr(dbt, "run", fail)
    with pytest.raises(RuntimeError, match="dbt failed"):
        command_line.main(["pipeline", "both"])
    assert [step for step, _ in steps] == ["ingest"]


@pytest.mark.parametrize(
    ("args", "message"),
    [
        (["ingest", "nope"], "Choose from: both, no_export"),
        (["ingest", "../both"], "no pipeline called"),
        (["export", "no_export"], "has no export step"),
        (["ingest", "both", "--limit", "0"], "--limit"),
        (["ingest", "both", "--limit", "1", "--env", "prd"], "--limit"),
        (["transform", "both", "--limit", "1"], "--limit"),
        (["pipeline", "both", "--limit", "1"], "--limit"),
        (["ingest", "both", "--env", "prod"], "invalid choice"),
    ],
)
def test_bad_commands_are_refused(steps, capsys, args, message):
    with pytest.raises(SystemExit):
        command_line.main(args)
    assert message in capsys.readouterr().err
    assert steps == []


@pytest.mark.parametrize(
    "env",
    [
        {},
        {"GITHUB_REF": "refs/heads/main"},
        {"CLAUDE_CODE_REMOTE": "true", "GITHUB_REF": "refs/heads/main"},
        {"GITHUB_ACTIONS": "true", "GITHUB_REF": "refs/heads/feature"},
        {"GITHUB_ACTIONS": "true", "GITHUB_REF": "refs/pull/2/merge"},
    ],
)
@pytest.mark.parametrize("step", ["ingest", "transform", "export", "pipeline"])
def test_prd_is_refused_outside_main(steps, monkeypatch, env, step):
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    with pytest.raises(SystemExit, match="Refusing"):
        command_line.main([step, "both", "--env", "prd"])
    assert steps == []


def test_prd_runs_on_main(steps, monkeypatch):
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.setenv("GITHUB_REF", "refs/heads/main")
    command_line.main(["ingest", "both", "--env", "prd"])
    assert steps == [("ingest", Run("both", env="prd"))]


def test_dev_runs_are_recorded_until_the_step_fails(steps, monkeypatch):
    command_line.main(["pipeline", "both", "--full"])
    command_line.main(["ingest", "both"])
    record = command_line.last_runs("both")
    assert {step: run["full"] for step, run in record.items()} == {
        "ingest": False,
        "transform": True,
        "export": True,
    }
    assert record["ingest"]["started"] <= record["ingest"]["finished"]

    def fail(run):
        raise RuntimeError("dbt failed")

    monkeypatch.setattr(dbt, "run", fail)
    with pytest.raises(RuntimeError):
        command_line.main(["transform", "both"])
    assert command_line.last_runs("both").keys() == {"ingest", "export"}


def test_limited_and_prd_runs_are_not_recorded(steps, monkeypatch):
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.setenv("GITHUB_REF", "refs/heads/main")
    command_line.main(["ingest", "both", "--env", "prd"])
    command_line.main(["ingest", "both", "--limit", "1"])
    assert command_line.last_runs("both") == {}
