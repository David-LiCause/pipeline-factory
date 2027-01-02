"""The pipeline routes, with the real pipelines and with made-up ones."""

import pytest
from fastapi.testclient import TestClient
from pipeline_factory_api import catalog
from pipeline_factory_api.main import app

from shared.readme import PROPOSED, parse_readme
from shared.run import STEPS, has_step
from shared.settings import ROOT

client = TestClient(app)
NAMES = sorted(file.parent.name for file in (ROOT / "pipelines").glob("*/README.md"))
DEMO = """---
status: built
---

# demo

## Intent

**Purpose:** list items, and
keep them (Q1)

**Schedule:** Mondays at 12:17 UTC,
not turned on yet (Q1)
"""


@pytest.fixture
def demo(tmp_path, monkeypatch):
    """A repo whose only pipeline is a README, with other READMEs around it."""
    folder = tmp_path / "pipelines/demo"
    folder.mkdir(parents=True)
    (folder / "README.md").write_text(DEMO)
    (tmp_path / "README.md").write_text("# not a pipeline")
    (tmp_path / "private").mkdir()
    (tmp_path / "private/README.md").write_text("# not a pipeline")
    monkeypatch.setattr(catalog, "PIPELINES", tmp_path / "pipelines")
    return folder


def test_every_folder_with_a_readme_is_listed():
    assert [pipeline["name"] for pipeline in client.get("/api/pipelines").json()] == NAMES


@pytest.mark.parametrize("name", NAMES)
def test_each_pipeline_matches_its_folder(name):
    detail = client.get(f"/api/pipelines/{name}").json()
    text = (ROOT / "pipelines" / name / "README.md").read_text()
    readme = parse_readme(text, name)
    planned = ["ingest", "transform"] + ["export"] * bool(readme.tables("Data export"))
    unbuilt = [step for step in planned if not has_step(name, step)]
    assert detail["in_progress"] == ("Data export" not in readme.sections or unbuilt != [])
    assert detail["approved"] == (PROPOSED not in text and "## Open questions" not in text)
    assert detail["purpose"].split() == readme.intent("Purpose").split() != []
    assert detail["steps_built"] == [step for step in STEPS if has_step(name, step)]
    assert detail["readme"].startswith(f"# {name}\n")
    assert detail["readme"] in text
    # The list has the same values, and leaves out the longer ones.
    (listed,) = [entry for entry in client.get("/api/pipelines").json() if entry["name"] == name]
    assert listed == {key: detail[key] for key in listed}
    assert detail.keys() - listed.keys() == {"readme", "graph"}


def test_a_pipeline_can_be_only_a_readme(demo):
    summary = {
        "name": "demo",
        "purpose": "list items, and keep them",
        "in_progress": True,
        "approved": True,
        "steps_built": [],
    }
    assert client.get("/api/pipelines").json() == [summary]
    assert client.get("/api/pipelines/demo").json() == summary | {
        "readme": DEMO.split("---\n")[2].strip(),
        "graph": {"nodes": [], "edges": []},
    }


def test_a_step_is_built_once_its_folder_has_code(demo):
    for step, file in [("export", "__init__.py"), ("transform", "dbt_project.yml")]:
        (demo / step).mkdir()
        (demo / step / file).touch()
    (demo / "ingest/__pycache__").mkdir(parents=True)  # what git leaves behind
    assert client.get("/api/pipelines/demo").json()["steps_built"] == ["transform", "export"]


@pytest.mark.parametrize(
    ("export", "built", "in_progress"),
    [
        ("### items", ["ingest"], True),
        ("### items", ["ingest", "transform"], True),
        ("### items", ["ingest", "transform", "export"], False),
        ("None.", ["ingest", "transform"], False),
        ("None.", ["ingest"], True),
        (None, ["ingest", "transform"], True),  # the README doesn't say yet
    ],
)
def test_it_is_in_progress_until_every_planned_step_has_code(demo, export, built, in_progress):
    section = f"\n## Data export\n\n{export}\n" if export else ""
    # Open questions are about approval, so they don't change it.
    questions = "\n## Open questions\n\n- Which ones?\n"
    (demo / "README.md").write_text(DEMO + section + questions)
    for step in built:
        (demo / step).mkdir()
        (demo / step / ("dbt_project.yml" if step == "transform" else "__init__.py")).touch()
    assert client.get("/api/pipelines").json()[0]["in_progress"] is in_progress
    assert client.get("/api/pipelines/demo").json()["in_progress"] is in_progress


def test_the_note_from_ai_means_it_is_not_approved(demo):
    note = f"# demo\n\n{PROPOSED} Nobody has been asked."
    (demo / "README.md").write_text(DEMO.replace("# demo", note))
    assert client.get("/api/pipelines/demo").json()["approved"] is False


@pytest.mark.parametrize(
    ("section", "approved"),
    [
        ("- **T1. Which ones?**\n  - **Found:** two\n  - **Suggested:** both", False),
        ("- Which ones?", False),  # a draft that doesn't follow the format yet
        ("None.", True),
    ],
)
def test_open_questions_mean_it_is_not_approved(demo, section, approved):
    (demo / "README.md").write_text(f"{DEMO}\n## Open questions\n\nA sentence.\n\n{section}\n")
    assert client.get("/api/pipelines").json()[0]["approved"] is approved
    assert client.get("/api/pipelines/demo").json()["approved"] is approved


def test_a_readme_in_the_wrong_format_still_shows(demo):
    (demo / "README.md").write_text("Just started")
    detail = client.get("/api/pipelines/demo").json()
    assert (detail["in_progress"], detail["purpose"]) == (True, "")
    assert detail["readme"] == "Just started"


@pytest.mark.parametrize(
    "name",
    [
        "nope",
        "DEMO",
        "..",
        "%2e%2e",
        "..%2fprivate",
        "..%2f..%2fprivate",
        "demo%2f..%2f..%2fprivate",
        "demo%2f..",
        "..%5cprivate",
        "%2fetc",
        "*",
        "demo%00",
    ],
)
def test_any_other_name_is_not_found(demo, name):
    assert client.get(f"/api/pipelines/{name}").status_code == 404


@pytest.mark.parametrize("name", ["", ".", "..", "../private", "demo/..", "demo/../../private"])
def test_a_name_cannot_reach_another_folder(demo, name):
    assert catalog.get_pipeline(name) is None
