"""Rules about the whole repo: workflows, commands and protected paths."""

import re
import subprocess

import helpers
import pytest
import yaml

from shared.settings import ROOT

WORKFLOWS = {
    file.name: yaml.load(file.read_text(), yaml.BaseLoader)
    for file in sorted((ROOT / ".github/workflows").glob("*.yml"))
}
GATE = "pr-manual-approval-gate.yml"
# standards/docs/testing.md says why these have no partner.
ONLY_COMMANDS = {"lint", "pytest", "dbt-checks", "conformance-tests", "metrics"}
ONLY_WORKFLOWS = {"pr-checks", "pr-manual-approval-gate"}


def schedule_problems(filename: str, workflow: dict) -> list[str]:
    """What's wrong with one schedule-<pipeline>.yml."""
    name = filename.removeprefix("schedule-").removesuffix(".yml")
    problems = []
    if name not in helpers.pipelines():
        problems.append(f"there's no pipeline called {name}")
    jobs = list(workflow["jobs"].values())
    if [job.get("uses") for job in jobs] != ["./.github/workflows/run-pipeline.yml"]:
        return [*problems, "it should have one job, which calls run-pipeline.yml"]
    given = jobs[0]["with"]
    if (given.get("name"), given.get("env")) != (name, "prd"):
        problems.append(f"it should run {name} in prd")
    if workflow.get("concurrency") != {"group": f"{name}-prd", "queue": "max"}:
        problems.append(f"its queue should be {name}-prd, with queue: max")
    if jobs[0].get("secrets") == "inherit":
        problems.append("it should name each secret it needs, not use inherit")
    return problems


@pytest.mark.parametrize("filename", [name for name in WORKFLOWS if name.startswith("schedule-")])
def test_each_schedule_runs_its_own_pipeline(filename):
    assert schedule_problems(filename, WORKFLOWS[filename]) == []


def test_commands_and_workflows_have_the_same_names():
    targets = set(re.findall(r"^([a-z-]+):(?!=| export)", (ROOT / "Makefile").read_text(), re.M))
    workflows = {
        name.removesuffix(".yml")
        for name in WORKFLOWS
        if not name.startswith("schedule-") and name not in helpers.OLD_WORKFLOWS
    }
    assert targets - ONLY_COMMANDS == workflows - ONLY_WORKFLOWS


def test_only_the_gate_runs_from_main_on_a_pull_request():
    triggers = {name: workflow["on"] for name, workflow in WORKFLOWS.items()}
    assert [name for name, on in triggers.items() if "pull_request_target" in on] == [GATE]


def test_the_gate_cannot_log_in_or_run_the_pull_requests_code():
    gate = WORKFLOWS[GATE]
    jobs = gate["jobs"].values()
    permissions = [gate["permissions"], *(job.get("permissions", {}) for job in jobs)]
    assert all(set(given) <= {"pull-requests"} for given in permissions)
    assert all("uses" not in step for job in jobs for step in job["steps"])
    assert gate["jobs"]["approve"]["environment"] == "standards-review"


def test_the_checks_that_the_ruleset_requires_keep_their_names():
    gate, checks = WORKFLOWS[GATE]["jobs"], WORKFLOWS["pr-checks.yml"]["jobs"]
    assert [job["name"] for job in gate.values()] == ["Protected paths", "Manual approval"]
    assert [job["name"] for job in checks.values()] == ["Checks", "Open questions"]
    assert [job["name"] for job in WORKFLOWS["unit-tests.yml"]["jobs"].values()] == ["Unit tests"]


@pytest.mark.parametrize(
    ("path", "protected"),
    [
        ("standards/docs/names.md", True),
        ("infrastructure/main.tf", True),
        ("shared/run.py", True),
        (".github/workflows/schedule-cms_medicare_ncd.yml", True),
        (".agents/skills/bigquery-notebook/SKILL.md", True),
        (".claude/settings.json", True),
        (".dlt/config.toml", True),
        ("pipelines/cms_medicare_ncd/README.md", True),
        ("README.md", True),
        ("AGENTS.md", True),
        ("Makefile", True),
        ("pyproject.toml", True),
        (".sqlfluff", True),
        ("conftest.py", True),
        ("pipelines/cms_medicare_ncd/ingest/pipeline.py", False),
        ("pipelines/cms_medicare_ncd/transform/README.md", False),
        ("notebooks/cms_medicare_ncd/profile.py", False),
        ("docs/README.md", False),
        ("uv.lock", False),
    ],
)
def test_the_right_paths_are_protected(path, protected):
    pattern = WORKFLOWS[GATE]["jobs"]["detect"]["steps"][0]["env"]["PROTECTED"]
    # grep is what the workflow uses, and its patterns aren't quite the same as Python's.
    found = subprocess.run(["grep", "-qE", pattern], input=f"{path}\n", text=True)
    assert (found.returncode == 0) == protected


def test_instructions_are_in_agents_md():
    """By default, Claude Code stops reading AGENTS.md if there's a CLAUDE.md next to it."""
    command = ["git", "ls-files", "--cached", "--others", "--exclude-standard"]
    files = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, check=True).stdout
    names = {path.rsplit("/", 1)[-1] for path in files.splitlines()}
    assert not names & {"CLAUDE.md", "CLAUDE.local.md"}, "Use AGENTS.md instead"


def test_everything_in_pipelines_is_a_pipeline():
    loose = {path.name for path in (ROOT / "pipelines").iterdir() if path.is_file()}
    assert loose - helpers.GENERATED <= {"__init__.py"} | helpers.OLD_FILES


@pytest.mark.parametrize("name", sorted(helpers.NOT_MOVED))
def test_pipelines_that_have_moved_are_checked(name):
    """Once the old code is gone, NOT_MOVED in helpers.py has to get shorter."""
    assert (ROOT / "pipelines" / name / "pipeline.py").exists(), f"Take {name} out of NOT_MOVED"
