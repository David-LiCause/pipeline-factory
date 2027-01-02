"""Security rules for this repo alone. test_security.py has the ones it shares."""

from pathlib import Path

import yaml

ROOT = Path(__file__).parents[2]
WORKFLOWS = {
    file.name: yaml.load(file.read_text(), yaml.BaseLoader)
    for file in sorted((ROOT / ".github/workflows").glob("*.y*ml"))
}


def test_only_pipeline_runs_can_log_in_to_google_cloud():
    for name, workflow in WORKFLOWS.items():
        runs_a_pipeline = name.startswith(("run-", "schedule-", "integration-tests."))
        # With no permissions listed, a workflow would get the repo's default ones.
        given = [workflow["permissions"]]
        given += [job["permissions"] for job in workflow["jobs"].values() if "permissions" in job]
        for permissions in given:
            assert isinstance(permissions, dict), f"{name} should list each permission"
            can_write = {key for key, level in permissions.items() if level == "write"}
            assert can_write <= ({"id-token"} if runs_a_pipeline else set()), name
