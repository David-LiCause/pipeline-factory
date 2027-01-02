"""Rules about the whole repo: workflows, commands and protected paths."""

import json
import re
import subprocess
from fnmatch import fnmatchcase

import helpers
import pytest
import yaml

from shared.run import STEPS
from shared.settings import ROOT

WORKFLOWS = {
    file.name: yaml.load(file.read_text(), yaml.BaseLoader)
    for file in sorted((ROOT / ".github/workflows").glob("*.yml"))
}
GATE = "pr-manual-approval-gate.yml"
CHECKS = {  # each job in unit-tests.yml, and the part of `make unit-tests` that it runs
    "Lint": "lint",
    "Unit tests": "pytest",
    "Conformance tests": "conformance-tests",
    "dbt checks": "dbt-checks",
    "Security": "security",
    "Web app": "web-checks",
}
PARTS_OF_CHECKS = {
    *("ruff-check", "ruff-format", "dbt-parse", "sql-style"),
    *("python-security", "workflow-security", "package-audit", "secret-scan"),
}
# standards/docs/testing.md says why these have no partner.
ONLY_COMMANDS = {*CHECKS.values(), *PARTS_OF_CHECKS, "install-hooks", "metrics", "compare", "app"}
ONLY_WORKFLOWS = {"pr-checks", "pr-manual-approval-gate"}
# How a login that only one pipeline uses is passed on. An export's can also go to a tested branch.
ONE_PIPELINE = ("${{ inputs.name == '", "${{ (inputs.name == '")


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
        name.removesuffix(".yml") for name in WORKFLOWS if not name.startswith("schedule-")
    }
    assert targets - ONLY_COMMANDS == workflows - ONLY_WORKFLOWS


def test_integration_tests_can_run_each_step_in_dev():
    workflow = WORKFLOWS["integration-tests.yml"]
    choice = workflow["on"]["workflow_dispatch"]["inputs"]["step"]
    assert (choice["type"], choice["default"]) == ("choice", "pipeline")
    jobs = dict(workflow["jobs"])
    del jobs["refuse-branch"]
    assert choice["options"] == ["pipeline", *STEPS] == list(jobs)
    for step, job in jobs.items():
        no_branch = "" if step == "export" else " && inputs.branch == ''"
        assert job["if"] == f"inputs.step == '{step}'{no_branch}"
        assert job["uses"] == f"./.github/workflows/run-{step}.yml"
        assert job["with"]["env"] == "dev"
        accepted = WORKFLOWS[f"run-{step}.yml"]["on"]["workflow_call"]
        assert set(job["with"]) == set(accepted["inputs"])
        assert set(job["secrets"]) == set(accepted["secrets"])
        for name, secret in accepted["secrets"].items():
            if secret["required"] == "false":  # a login that only one pipeline uses
                assert job["secrets"][name].startswith(ONE_PIPELINE)


def test_only_an_export_in_dev_can_run_an_unmerged_claude_branch():
    for name, workflow in WORKFLOWS.items():
        if name not in ("integration-tests.yml", "run-export.yml"):
            assert "inputs.branch" not in json.dumps(workflow), name
    tests = WORKFLOWS["integration-tests.yml"]["jobs"]
    assert [step for step, job in tests.items() if "branch" in job.get("with", {})] == ["export"]
    refuse = tests["refuse-branch"]
    assert refuse["if"] == "inputs.step != 'export' && inputs.branch != ''"
    assert "exit 1" in refuse["steps"][0]["run"]

    steps = WORKFLOWS["run-export.yml"]["jobs"]["export"]["steps"]
    guard, checkout = steps[1], steps[2]  # refused before any code is fetched or any login is made
    assert guard["if"] == (
        "inputs.branch != '' && (inputs.env != 'dev' || !startsWith(inputs.branch, 'claude/'))"
    )
    assert "exit 1" in guard["run"]
    assert checkout["with"]["ref"] == (
        "${{ inputs.branch && format('refs/heads/{0}', inputs.branch) || '' }}"
    )
    # Runs on main, prd ones included, share a cache.
    uv = next(step for step in steps if "setup-uv" in step.get("uses", ""))
    assert uv["with"]["enable-cache"] == "${{ inputs.branch == '' }}"


@pytest.mark.parametrize("step", ["pipeline", *STEPS])
def test_a_run_started_by_hand_always_uses_dev(step):
    workflow = WORKFLOWS[f"run-{step}.yml"]
    form = workflow["on"]["workflow_dispatch"]["inputs"]
    called = workflow["on"]["workflow_call"]
    assert set(form) == set(called["inputs"]) - {"env", "branch"}
    given = []
    for job in workflow["jobs"].values():
        # The run workflows pass env on to each other, or to one `make` command.
        steps = [step["env"] for step in job.get("steps", []) if "env" in step]
        given += [job["with"]] if "with" in job else steps
    envs = [values["env"] for values in given if "env" in values]
    assert envs and set(envs) == {"${{ inputs.env || 'dev' }}"}
    # A called workflow that waited for its caller's place in the queue would never start.
    by_hand = f"github.workflow == '{workflow['name']}' && format('{{0}}-dev', inputs.name)"
    when_called = f"format('{{0}}-{step}', github.run_id)"
    group = f"${{{{ {by_hand} || {when_called} }}}}"
    assert workflow["concurrency"] == {"group": group, "queue": "max"}
    if step == "pipeline":  # it only passes logins on, and the steps below choose
        return
    for name, secret in called["secrets"].items():
        if secret["required"] == "false":  # a login that only one pipeline uses
            assert all(v[name].startswith(ONE_PIPELINE) for v in given if name in v)


def test_each_called_workflow_gets_every_secret_it_requires():
    for name, workflow in WORKFLOWS.items():
        for job in workflow["jobs"].values():
            if "uses" not in job:
                continue
            accepted = WORKFLOWS[job["uses"].rsplit("/", 1)[-1]]["on"]["workflow_call"] or {}
            secrets = accepted.get("secrets", {})
            required = {key for key, secret in secrets.items() if secret["required"] == "true"}
            assert required <= set(job.get("secrets", {})), name


def test_unmerged_code_cannot_get_the_login_that_saves_metrics():
    login = "METRICS_WRITE_DATABASE_URL"
    secret = f"secrets.{login}"
    on_main = "github.ref == 'refs/heads/main'"
    # GitHub only gives the login to a job that names this environment, which only main can use. A
    # tested branch's export also starts from main, so that job must not name it.
    environments = {
        "run-ingest.yml": f"${{{{ {on_main} && 'metrics' || '' }}}}",
        "run-transform.yml": f"${{{{ {on_main} && 'metrics' || '' }}}}",
        "run-export.yml": f"${{{{ {on_main} && inputs.branch == '' && 'metrics' || '' }}}}",
        "save-metrics.yml": "metrics",
    }
    values = dict.fromkeys(environments, f"${{{{ {secret} }}}}")
    values["run-export.yml"] = f"${{{{ inputs.branch == '' && {secret} || '' }}}}"
    for name, workflow in WORKFLOWS.items():
        uses = 0
        for job in workflow["jobs"].values():
            if "metrics" in json.dumps(job.get("environment", "")):
                assert job["environment"] == environments[name], name
            if login in job.get("secrets", {}):  # its caller only passes on the name
                assert job["secrets"][login] == f"${{{{ {secret} }}}}", name
                uses += 1
            for step in job.get("steps", []):
                if login in step.get("env", {}):
                    assert job["environment"] == environments[name], name
                    assert step["env"][login] == values[name], name
                    assert step["run"].startswith("make "), name
                    uses += 1
        assert json.dumps(workflow).count(secret) == uses, f"{name} uses the login elsewhere"
        assert (name in environments) <= (uses == 1), name
    triggers = WORKFLOWS["save-metrics.yml"]["on"]
    assert set(triggers) == {"push", "workflow_dispatch"}
    assert triggers["push"] == {"branches": ["main"]}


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


def test_every_pull_request_waits_for_approval_to_merge():
    job = WORKFLOWS[GATE]["jobs"]["merge"]
    assert job["environment"] == "merge-approval"
    # A skipped job counts as passed, and so does one that may fail.
    assert not {"if", "needs", "continue-on-error"} & set(job)


def test_the_checks_that_the_ruleset_requires_keep_their_names():
    gate, checks = WORKFLOWS[GATE]["jobs"], WORKFLOWS["pr-checks.yml"]["jobs"]
    assert [job["name"] for job in gate.values()] == [
        "Human approval to merge to main",
        "Collaborators only",
        "Detect protected files",
        "Human review of protected files",
    ]
    assert [job["name"] for job in checks.values()] == ["Checks"]
    assert [job["name"] for job in WORKFLOWS["unit-tests.yml"]["jobs"].values()] == list(CHECKS)


def test_security_runs_every_scanner():
    parts = re.search(r"^security: ([a-z -]+?) *(?:##|$)", (ROOT / "Makefile").read_text(), re.M)[1]
    assert parts.split() == ["python-security", "workflow-security", "package-audit", "secret-scan"]


def test_pull_requests_run_every_part_of_unit_tests():
    makefile = (ROOT / "Makefile").read_text()
    parts = re.search(r"^unit-tests: ([a-z -]+?) *(?:##|$)", makefile, re.M)[1].split()
    assert sorted(parts) == sorted(CHECKS.values())
    for job in WORKFLOWS["unit-tests.yml"]["jobs"].values():
        commands = [step["run"] for step in job["steps"] if "run" in step]
        part = CHECKS[job["name"]]
        if part == "security":  # the one scanner that uv doesn't install
            assert commands.pop(0) == ".github/hooks/install-gitleaks.sh"
        assert commands in ([f"make {part}"], [f"make -k {part}"])
        # A skipped job counts as passed, and so does one that may fail.
        assert not {"if", "continue-on-error"} & {*job, *(key for s in job["steps"] for key in s)}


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
        ("apps/README.md", False),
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


def refused(command: str) -> bool:
    """Whether .claude/settings.json refuses a command, by the rules Claude Code uses."""
    rules = json.loads((ROOT / ".claude/settings.json").read_text())["permissions"]["deny"]
    patterns = [rule[5:-1] for rule in rules if rule.startswith("Bash(")]
    return any(
        fnmatchcase(command, pattern)
        # "gh pr merge *" also matches "gh pr merge", if that's its only wildcard.
        or (pattern.count("*") == 1 and pattern.endswith(" *") and command == pattern[:-2])
        for pattern in patterns
    )


def test_the_agent_settings_only_allow_dev_runs():
    settings = json.loads((ROOT / ".claude/settings.json").read_text())
    assert set(settings) == {"$schema", "permissions", "hooks"}
    # A hook runs without asking, so this is the only one: it sets up the secret scan in the cloud.
    command = '"$CLAUDE_PROJECT_DIR"/.github/hooks/start-cloud-session.sh'
    hook = {"type": "command", "command": command, "timeout": 120}
    assert settings["hooks"] == {"SessionStart": [{"matcher": "startup|resume", "hooks": [hook]}]}
    assert set(settings["permissions"]) == {"allow", "deny"}
    # It always uses dev. Anything else added here would run without asking the owner.
    assert settings["permissions"]["allow"] == ["Bash(gh workflow run integration-tests.yml *)"]


def test_agents_can_only_start_workflows_that_use_dev():
    for file, workflow in WORKFLOWS.items():
        if "workflow_dispatch" not in workflow["on"]:
            continue
        envs = [job.get("with", {}).get("env") for job in workflow["jobs"].values()]
        for name in (file, f"'{workflow['name']}'"):
            assert refused(f"gh workflow run {name} --ref main") == ("prd" in envs), name


@pytest.mark.parametrize(
    "command",
    [
        "gh pr merge",
        "gh pr merge 12 --merge",
        "gh api -X PUT repos/{owner}/{repo}/pulls/12/merge",
        "gh api repos/{owner}/{repo}/pulls/12/merge -X PUT -f merge_method=merge",
        "gh api repos/{owner}/{repo}/merges -f base=main -f head=claude/x",
        "gh api graphql -f query='mutation { mergePullRequest(input: {}) { clientMutationId } }'",
        "gh api repos/{owner}/{repo}/actions/runs/1/pending_deployments -f state=approved",
        "gh pr review 12 --approve",
        "gh workflow run schedule-cms_medicare_ncd.yml",
        "gh workflow run --ref main schedule-cms_medicare_ncd.yml -f full=true",
        "gh workflow run 'Schedule: cms_medicare_ncd'",
        "gh workflow enable schedule-cms_medicare_ncd.yml",
        "gh run rerun 1 --failed",
        "gh api repos/{owner}/{repo}/actions/workflows/1/dispatches -f ref=main",
        "gh api -X PUT repos/{owner}/{repo}/actions/workflows/1/enable",
        "gh api -X POST repos/{owner}/{repo}/actions/runs/1/rerun-failed-jobs",
        "git push origin main",
        "git push origin main --force",
        "git push origin HEAD:main",
        "git push origin HEAD:refs/heads/main",
        "gh api -X PATCH repos/{owner}/{repo}/git/refs/heads/main -f sha=abc",
        "gh repo edit --visibility public",
        "gh repo delete --yes",
        "gh api repos/{owner}/{repo}/rulesets --input ruleset.json",
        "gh api -X DELETE repos/{owner}/{repo}/rulesets/1",
        "gh api repos/{owner}/{repo}/rulesets/1 --method PUT -f enforcement=disabled",
        "gh api --method=PUT repos/{owner}/{repo}/environments/prd --input prd.json",
        "gh api repos/{owner}/{repo}/environments/prd -X PUT -F can_admins_bypass=true",
        "gh api -f name=x repos/{owner}/{repo}/environments/prd/deployment-branch-policies",
        "gh api -X DELETE repos/{owner}/{repo}/branches/main/protection",
        "gh api repos/{owner}/{repo}/branches/main/protection/enforce_admins -XPOST",
        "gh api -X PUT repos/{owner}/{repo}/actions/permissions -F enabled=true",
        "gh api repos/{owner}/{repo}/actions/permissions/workflow --method PUT --input p.json",
    ],
)
def test_agents_are_refused_what_only_the_owner_does(command):
    assert refused(command)


@pytest.mark.parametrize(
    "command",
    [
        "git push -u origin claude/issue-21-demo-build-ingest",
        "git merge origin/main",
        "gh workflow run integration-tests.yml --ref main -f name=cms_medicare_ncd -f step=ingest",
        "gh api repos/{owner}/{repo}/pulls -f head=claude/x -f base=main -F body=@pr.md",
        "gh api repos/{owner}/{repo}/pulls/12/comments/3/replies -f body=Done",
        "gh api repos/{owner}/{repo}/issues/12/labels -f labels[]=blocked",
        "gh api repos/{owner}/{repo}/issues/12/comments -f body='The prd/dev environments differ'",
        "gh api repos/owner/pipeline-factory/rulesets --jq '.[].name'",
        "gh api --paginate repos/{owner}/{repo}/environments",
        "gh api repos/{owner}/{repo}/branches/main/protection",
        "gh api repos/{owner}/{repo}/actions/permissions/workflow",
        "gh workflow list --all",
        "gh run view 1 --log-failed",
    ],
)
def test_agents_can_still_do_their_work(command):
    assert not refused(command)


def test_instructions_are_in_agents_md():
    """By default, Claude Code stops reading AGENTS.md if there's a CLAUDE.md next to it."""
    command = ["git", "ls-files", "--cached", "--others", "--exclude-standard"]
    files = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, check=True).stdout
    names = {path.rsplit("/", 1)[-1] for path in files.splitlines()}
    assert not names & {"CLAUDE.md", "CLAUDE.local.md"}, "Use AGENTS.md instead"


@pytest.mark.parametrize(
    "skill", sorted((ROOT / ".agents/skills").glob("*/")), ids=lambda p: p.name
)
def test_each_skill_is_linked_and_named_after_its_folder(skill):
    header = yaml.safe_load((skill / "SKILL.md").read_text().split("---")[1])
    assert header["name"] == skill.name
    assert header["description"]
    link = ROOT / ".claude/skills" / skill.name
    assert link.is_symlink(), f"Link it: ln -s ../../.agents/skills/{skill.name} .claude/skills/"
    assert link.resolve() == skill.resolve()


def test_every_link_to_a_skill_works():
    links = (ROOT / ".claude/skills").iterdir()
    assert {link.name for link in links} == {p.name for p in (ROOT / ".agents/skills").glob("*/")}


@pytest.mark.parametrize(
    "file",
    [*(ROOT / ".agents/skills").glob("*/SKILL.md"), *(ROOT / "standards").glob("docs/*.md")],
    ids=lambda path: str(path.relative_to(ROOT)),
)
def test_links_between_skills_and_standards_work(file):
    for path, anchor in re.findall(r"\]\((?!http)([^)#]*)(?:#([^)]+))?\)", file.read_text()):
        target = (file.parent / path).resolve() if path else file
        assert target.exists(), path
        if anchor:
            titles = re.findall(r"^#+ (.+)$", target.read_text(), re.MULTILINE)
            slugs = {re.sub(r"[^\w\- ]", "", title.lower()).replace(" ", "-") for title in titles}
            assert anchor in slugs, f"{path}#{anchor}"


def test_everything_in_pipelines_is_a_pipeline():
    loose = {path.name for path in (ROOT / "pipelines").iterdir() if path.is_file()}
    assert loose - helpers.GENERATED <= {"__init__.py"}
