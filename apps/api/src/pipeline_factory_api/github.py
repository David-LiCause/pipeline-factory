"""Starts a run on GitHub Actions, and follows it, with the `gh` command of whoever runs the app.

It only knows the two workflows below. Neither can use prd, and a test checks that.
"""

import json
import subprocess
import threading
import time

from pipeline_factory_api.contracts.metrics import Check, GitHubRun
from shared.settings import ROOT

# Each check's file in .github/workflows/, and what its runs are called before the pipeline's name.
WORKFLOWS: dict[Check, tuple[str, str]] = {
    "cost": ("integration-tests.yml", "Integration tests"),
    "coverage": ("save-metrics.yml", "Save metrics"),
}
APPEARS_WITHIN = 20  # seconds. GitHub lists a new run a little after it accepts it
STARTING = threading.Lock()  # so that two clicks can't start two runs


class GitHubError(Exception):
    """The message is safe to show."""


def start(check: Check, pipeline: str) -> GitHubRun:
    """Start a run from main, or return the one that's already running."""
    with STARTING:
        before = latest(check, pipeline)
        if before and before.status == "running":
            return before
        file, _ = WORKFLOWS[check]
        gh("workflow", "run", file, "--ref", "main", "-f", f"name={pipeline}")
        deadline = time.monotonic() + APPEARS_WITHIN
        while time.monotonic() < deadline:
            run = latest(check, pipeline)
            if run and (before is None or run.id != before.id):
                return run
            time.sleep(1)
    raise GitHubError("GitHub accepted the run, but hasn't listed it yet. Reload in a minute.")


def latest(check: Check, pipeline: str) -> GitHubRun | None:
    """The last run started by hand for this pipeline, found by its title."""
    file, title = WORKFLOWS[check]
    fields = "databaseId,displayTitle,status,url,createdAt"
    options = ["--event", "workflow_dispatch", "--limit", "50", "--json", fields]
    for run in json.loads(gh("run", "list", "--workflow", file, *options)):
        if run["displayTitle"] == f"{title}: {pipeline}":
            return GitHubRun(
                id=run["databaseId"],
                status="completed" if run["status"] == "completed" else "running",
                url=run["url"],
                started_at=run["createdAt"],
            )
    return None


def gh(*args: str) -> str:
    try:
        result = subprocess.run(
            ["gh", *args], cwd=ROOT, capture_output=True, text=True, timeout=20, check=True
        )
    except FileNotFoundError:
        raise GitHubError("Install GitHub's `gh` command to start runs.") from None
    except subprocess.SubprocessError:
        raise GitHubError("GitHub didn't accept that. Check `gh auth status`.") from None
    return result.stdout
