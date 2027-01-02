"""The commands that make runs, tested with a stand-in for uv that only prints them."""

import os
import subprocess

import pytest

from shared.settings import ROOT


@pytest.fixture
def make(tmp_path):
    uv = tmp_path / "uv"
    uv.write_text('#!/bin/sh\nshift 4\necho "$*"\n')  # drop "run python -m shared.run"
    uv.chmod(0o755)

    def run(*args: str, **variables: str) -> subprocess.CompletedProcess:
        env = {"PATH": f"{tmp_path}:{os.environ['PATH']}", **variables}
        return subprocess.run(["make", *args], cwd=ROOT, env=env, capture_output=True, text=True)

    return run


@pytest.mark.parametrize(
    ("args", "expected"),
    [
        ("run-ingest name=a", ["ingest a --env dev"]),
        ("metrics name=a", ["a"]),
        ("save-metrics", ["--save"]),
        ("save-metrics name=a", ["--save a"]),
        ("compare name=a since=2027-01-01 ignore=x,y", ["a --since 2027-01-01 --ignore x,y"]),
        ("compare tables=a.b=c.d", ["--tables a.b=c.d"]),
        ("run-ingest name=a limit=3", ["ingest a --env dev --limit 3"]),
        ("run-transform name=a env=prd", ["transform a --env prd"]),
        ("run-export name=a full=1", ["export a --env dev --full"]),
        ("run-pipeline name=a full=false", ["pipeline a --env dev"]),
        ("integration-tests name=a env=prd", ["pipeline a --env dev"]),
        ("integration-tests name=a step=ingest twice=1", ["ingest a --env dev"] * 2),
    ],
)
def test_options_become_arguments(make, args, expected):
    assert make(*args.split()).stdout.splitlines() == expected


def test_options_can_come_from_the_environment(make):
    """This is how the workflows pass them."""
    result = make("run-ingest", name="a", env="prd", full="1")
    assert result.stdout == "ingest a --env prd --full\n"


def test_a_missing_name_stops_with_a_clear_message(make):
    result = make("run-ingest")
    assert result.returncode
    assert "Add name=<pipeline>" in result.stderr
    assert result.stdout == ""


def test_a_name_from_a_workflow_cannot_run_code(make, tmp_path):
    made = tmp_path / "made"
    for name in (f'"; touch {made}; "', f"$(touch {made})", f"$(shell touch {made})"):
        make("run-ingest", name=name)
    assert not made.exists()
