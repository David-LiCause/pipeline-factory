"""Starting runs: what starts, and who is refused. `gh` is a stand-in that notes how it was used."""

import json
import os
import subprocess
import sys

import pytest
import yaml
from fastapi.testclient import TestClient
from pipeline_factory_api import github
from pipeline_factory_api.contracts.metrics import Check
from pipeline_factory_api.main import app

from shared.settings import ROOT

NAME = "cms_medicare_ncd"
SAME_PAGE = {"sec-fetch-site": "same-origin"}
client = TestClient(app, base_url="http://localhost:5173", headers=SAME_PAGE)
GH = """#!/bin/sh
cd "$(dirname "$0")"
echo "$*" >> calls
case "$1 $2" in
  "run list") cat runs.json ;;
  "workflow run") [ ! -f refuse ] || { echo "secret-token" >&2; exit 1; }; cp next.json runs.json ;;
esac
"""


def listed(id: int, title: str, status: str) -> dict:
    return {
        "databaseId": id,
        "displayTitle": title,
        "status": status,
        "url": f"https://github.com/o/r/actions/runs/{id}",
        "createdAt": "2027-01-02T04:00:00Z",
    }


class FakeGitHub:
    def __init__(self, folder):
        self.folder = folder
        (folder / "gh").write_text(GH)
        (folder / "gh").chmod(0o755)
        self.lists([])

    def lists(self, runs, after_starting=()):
        (self.folder / "runs.json").write_text(json.dumps(list(runs)))
        (self.folder / "next.json").write_text(json.dumps([*after_starting, *runs]))

    @property
    def started(self) -> list[str]:
        calls = self.folder / "calls"
        lines = calls.read_text().splitlines() if calls.exists() else []
        return [line for line in lines if not line.startswith("run list ")]


@pytest.fixture(autouse=True)
def fake_github(tmp_path, monkeypatch):
    """Always on, so no test can reach the real one."""
    monkeypatch.setenv("PATH", f"{tmp_path}:{os.environ['PATH']}")
    return FakeGitHub(tmp_path)


@pytest.fixture
def local_app(monkeypatch):
    monkeypatch.setattr(app.state, "runs_allowed", True, raising=False)


def start(check: str, name: str = NAME, **options):
    return client.post(f"/api/pipelines/{name}/runs/{check}", **options)


@pytest.mark.parametrize(
    ("check", "file", "title"),
    [
        ("cost", "integration-tests.yml", "Integration tests"),
        ("coverage", "save-metrics.yml", "Save metrics"),
    ],
)
def test_it_starts_a_run_from_main_and_follows_it(local_app, fake_github, check, file, title):
    others = [listed(3, f"{title}: {NAME} (ingest)", "queued"), listed(2, f"{title}: x", "queued")]
    old = listed(1, f"{title}: {NAME}", "completed")
    fake_github.lists([*others, old], [listed(4, f"{title}: {NAME}", "queued")])
    path = f"/api/pipelines/{NAME}/runs/{check}"
    assert client.get(path).json()["id"] == 1
    # Anything else in the request is ignored.
    extra = {"env": "prd", "ref": "other", "step": "export", "full": True, "name": "hugging_face"}
    run = start(check, params=extra, json=extra | {"inputs": extra}).json()
    assert (run["id"], run["status"]) == (4, "running")
    assert fake_github.started == [f"workflow run {file} --ref main -f name={NAME}"]
    # It's still running, so a second click starts nothing.
    assert start(check).json()["id"] == 4
    assert len(fake_github.started) == 1


def test_a_refusal_is_explained_without_its_details(local_app, fake_github):
    (fake_github.folder / "refuse").touch()
    response = start("coverage")
    assert response.status_code == 502
    assert response.json() == {"detail": "GitHub didn't accept that. Check `gh auth status`."}


def test_runs_are_off_unless_make_app_turns_them_on(fake_github):
    for check in github.WORKFLOWS:
        assert start(check).status_code == 403
        assert client.get(f"/api/pipelines/{NAME}/runs/{check}").status_code == 403
    assert client.get(f"/api/pipelines/{NAME}/metrics").json()["can_run"] == []
    assert not (fake_github.folder / "calls").exists()


@pytest.mark.parametrize(
    "headers",
    [
        {"sec-fetch-site": "cross-site"},
        {"sec-fetch-site": "same-site"},  # another app on this machine
        {"sec-fetch-site": "none"},
        {"sec-fetch-site": ""},
        {"host": "evil.example"},  # a domain that its owner pointed at this machine
        {"host": "localhost.evil.example:5173"},
    ],
)
def test_another_website_cannot_start_a_run(local_app, fake_github, headers):
    assert start("cost", headers=headers).status_code == 403
    assert fake_github.started == []


def test_a_request_without_the_browsers_header_is_refused(local_app, fake_github):
    bare = TestClient(app, base_url="http://localhost:5173")
    assert bare.post(f"/api/pipelines/{NAME}/runs/cost").status_code == 403
    assert fake_github.started == []


@pytest.mark.parametrize(
    ("check", "name", "status"),
    [
        ("cost", "nope", 404),
        ("cost", "--help", 404),
        ("cost", f"{NAME} -f step=export", 404),
        ("prd", NAME, 422),
        ("schedule-cms_medicare_ncd.yml", NAME, 422),
        ("integration-tests.yml", NAME, 422),
    ],
)
def test_only_known_checks_and_pipelines_are_accepted(local_app, fake_github, check, name, status):
    assert start(check, name).status_code == status
    assert fake_github.started == []


def test_what_can_run_depends_on_the_code(local_app, fake_github, tmp_path, monkeypatch):
    def can_run(name: str) -> list[str]:
        return client.get(f"/api/pipelines/{name}/metrics").json()["can_run"]

    monkeypatch.setattr("pipeline_factory_api.catalog.PIPELINES", tmp_path / "pipelines")
    files = [None, "ingest/__init__.py", "transform/dbt_project.yml"]
    for file, expected in zip(files, [[], ["coverage"], ["cost", "coverage"]], strict=True):
        path = tmp_path / "pipelines/demo" / (file or "README.md")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.touch()
        assert can_run("demo") == expected
        for check in {"cost", "coverage"} - set(expected):
            assert start(check, "demo").status_code == 409
    assert fake_github.started == []


def test_no_run_can_use_prd():
    """The app starts only these two, and nothing in either one can lead to prd."""
    assert set(github.WORKFLOWS) == set(Check.__args__)
    assert {file for file, _ in github.WORKFLOWS.values()} == {
        "integration-tests.yml",
        "save-metrics.yml",
    }
    for file, title in github.WORKFLOWS.values():
        workflow = yaml.load((ROOT / ".github/workflows" / file).read_text(), yaml.BaseLoader)
        assert "env" not in workflow["on"]["workflow_dispatch"]["inputs"]
        for job in workflow["jobs"].values():
            if "uses" in job:  # it calls a workflow that runs a pipeline
                assert job["with"]["env"] == "dev"
            else:
                steps = json.dumps([job.get("env"), job["steps"]])
                assert "prd" not in steps and "make run-" not in steps
        # How the app finds its run.
        assert workflow["run-name"].startswith(f"{title}: ${{{{ inputs.name ")


def test_only_make_app_uses_the_local_entry_file_and_only_on_this_machine():
    command = ["make", "-n", "app"]
    shown = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, check=True).stdout
    assert "pipeline_factory_api.local:app" in shown
    assert "--host 127.0.0.1" in shown and shown.count("--host") == 1
    script = "from pipeline_factory_api.local import app; print(app.state.runs_allowed)"
    env = os.environ | {"PYTHONPATH": f"{ROOT}:{ROOT / 'apps/api/src'}"}
    local = [sys.executable, "-c", script]
    assert subprocess.run(local, env=env, capture_output=True, text=True).stdout == "True\n"
    tracked = ["git", "grep", "-lE", "runs_allowed = True|pipeline_factory_api.local", "--", "."]
    files = subprocess.run(tracked, cwd=ROOT, capture_output=True, text=True).stdout.split()
    tests = os.path.relpath(__file__, ROOT)
    assert set(files) - {tests} <= {"Makefile", "apps/api/src/pipeline_factory_api/local.py"}
