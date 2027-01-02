"""Tests the tests: a pipeline made from the templates passes, and broken copies of it fail.

Each copy below is a whole pipeline in a temporary folder, with one thing wrong.
"""

import os
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import helpers
import pytest
import yaml
from test_repo import schedule_problems

from shared import dbt
from shared.settings import ROOT

HERE = Path(__file__).parent
sys.path.insert(0, str(ROOT / "standards/templates"))
import new_pipeline  # noqa: E402

# What an agent would write in place of each TODO, longest first.
ANSWERS = {
    "TODO_table": "items",
    "TODO_model": "items",
    "TODO_mart": "items",
    "TODO_export": "item_list",
    "TODO_key": "id",
    "TODO_url": "https://example.com/items",
    "TODO: one row per what": "one row per item",
}
AFTER_INGEST = """
## Data transform

Cleans the items.

**Business rules** (apply to every model):
- Keep every item

### mrt__items
- **Grain:** one row per item
- **Upstream:** src__items
- **Downstream:** item_list export
- **Business rules:** none beyond the above

## Data export

Sends the items to a CSV file.

**Business rules** (apply to every export):
- Replace the file each run

### item_list
- **Grain:** one row per item
- **Upstream:** mrt__items
- **Downstream:** a CSV file in the bucket
- **Business rules:** none beyond the above
"""
QUESTIONS = """
## Open questions

- **T1. Should old items be kept?**
  - **Found:** half are over ten years old
  - **Suggested:** yes
"""


def scaffold(root: Path, name: str, *parts: str) -> Path:
    """Make a pipeline from the templates, with every TODO filled in."""
    for part in parts:
        new_pipeline.add(name, part, root)
    folder = root / "pipelines" / name
    for file in [path for path in folder.rglob("*") if path.is_file()]:
        text = file.read_text()
        for gap, answer in ANSWERS.items():
            text = text.replace(gap, answer)
        file.write_text(re.sub(r'TODO\b[^"\n]*', "filled in", text))
    return folder


def edit(folder: Path, file: str, old: str, new: str) -> None:
    text = (folder / file).read_text()
    assert old in text, f"{file} has no {old!r}"
    (folder / file).write_text(text.replace(old, new))


def finish(folder: Path) -> None:
    """Add what the templates leave out: the models, and the README's last two sections."""
    models = folder / "transform/models"
    source = f"{{{{ source('{folder.name}', 'src__items') }}}}"
    (models / "stg/stg__items.sql").write_text(f"select id from {source}\n")
    (models / "mrt/mrt__items.sql").write_text("select id from {{ ref('stg__items') }}\n")
    edit(folder, "README.md", "status: building", "status: built")
    edit(folder, "README.md", "to be decided", "mrt__items")
    with (folder / "README.md").open("a") as readme:
        readme.write(AFTER_INGEST)


def wrong_prefix(folder):
    stg = folder / "transform/models/stg"
    (stg / "stg__items.sql").rename(stg / "items.sql")
    edit(folder, "transform/models/stg/_stg.yml", "stg__items", "items")
    edit(folder, "transform/models/mrt/mrt__items.sql", "stg__items", "items")


def no_key_test(folder):
    edit(folder, "transform/models/mrt/_mrt.yml", "[unique, not_null]", "[not_null]")


def no_description(folder):
    described = "    description: filled in\n    columns"
    edit(folder, "transform/models/mrt/_mrt.yml", described, "    columns")


def no_prd_check(folder):
    macro = "transform/macros/generate_schema_name.sql"
    edit(folder, macro, "shared.dataset_name()", "project_name ~ '__' ~ target.name")


def extra_folder(folder):
    (folder / "helpers").mkdir()
    (folder / "helpers/dates.py").write_text("")


def export_reads_stg(folder):
    edit(folder, "export/pipeline.py", ".mrt__items`", ".stg__items`")


def wrong_upstream(folder):
    edit(folder, "README.md", "- **Upstream:** src__items", "- **Upstream:** src__items, src__old")


def wrong_downstream(folder):
    edit(folder, "README.md", "- **Downstream:** mrt__items", "- **Downstream:** none")


def unknown_export(folder):
    edit(folder, "README.md", "- **Downstream:** item_list export", "- **Downstream:** none")


def own_dlt_pipeline(folder):
    edit(folder, "ingest/pipeline.py", "runner.build_pipeline(run, via_gcs=True)", "dlt.pipeline()")


def no_minimum(folder):
    edit(folder, "ingest/pipeline.py", '    "src__items": 1,\n', "")


def no_tests(folder):
    (folder / "tests/test_ingest.py").write_text('"""Nothing yet."""\n')


def other_name(folder):
    edit(folder, "ingest/pipeline.py", f'NAME = "{folder.name}"', 'NAME = "other"')


def step_not_in_readme(folder):
    readme = (folder / "README.md").read_text()
    start = readme.index("Sends the items")
    (folder / "README.md").write_text(readme[:start] + "None.\n")
    edit(folder, "README.md", "- **Downstream:** item_list export", "- **Downstream:** none")


def leftover_question(folder):
    edit(folder, "README.md", "- Keep every item", "- Keep every item (T1)")


# Each broken copy, and the only tests that should fail on it.
BROKEN = {
    wrong_prefix: {"test_the_prefix_of_each_model_matches_its_folder"},
    no_key_test: {"test_every_model_has_a_tested_key"},
    no_description: {"test_every_mart_has_a_description"},
    no_prd_check: {"test_writing_to_prd_is_refused"},
    extra_folder: {"test_nothing_is_in_an_unexpected_place"},
    export_reads_stg: {"test_it_only_reads_marts"},
    wrong_upstream: {"test_upstream_matches_dbt"},
    wrong_downstream: {"test_downstream_matches_dbt"},
    unknown_export: {"test_exports_and_marts_agree_about_each_other"},
    own_dlt_pipeline: {"test_it_uses_the_shared_runner"},
    no_minimum: {"test_every_source_table_has_a_minimum_row_count"},
    no_tests: {"test_it_has_tests"},
    other_name: {"test_one_name_is_used_everywhere"},
    step_not_in_readme: {"test_each_step_is_in_the_readme", "test_it_only_reads_marts"},
    leftover_question: {"test_the_readme_follows_the_format"},
}


@pytest.fixture(scope="module")
def root(tmp_path_factory):
    """A folder with a good pipeline, an unfinished one, and every broken copy."""
    root = tmp_path_factory.mktemp("repo")
    (root / "shared").mkdir()
    (root / "shared/transform").symlink_to(ROOT / "shared/transform")  # for packages.yml
    (root / "pipelines").mkdir()
    (root / "pipelines/__init__.py").touch()

    scaffold(root, "only_readme", "readme")
    good = scaffold(root, "demo_pipeline", "readme", "ingest", "transform", "export", "schedule")
    finish(good)
    dbt.manifest(good / "transform")  # installs dbt_packages
    for break_it in BROKEN:
        folder = scaffold(root, break_it.__name__, "readme", "ingest", "transform", "export")
        finish(folder)
        break_it(folder)
        # Copied, because installing them downloads a package.
        shutil.copy(good / "transform/package-lock.yml", folder / "transform")
        packages = "transform/dbt_packages"
        shutil.copytree(good / packages, folder / packages, symlinks=True)
    return root


@pytest.fixture(scope="module")
def failures(root, tmp_path_factory):
    """Check every pipeline in the folder, and get the tests that failed for each."""
    report = tmp_path_factory.mktemp("report") / "results.xml"
    files = [HERE / f"test_{part}.py" for part in ("pipeline", "ingest", "transform", "export")]
    result = subprocess.run(
        ["pytest", "-q", f"--junitxml={report}", *files],
        env=os.environ | {"PIPELINES_ROOT": str(root / "pipelines")},
        capture_output=True,
        text=True,
    )
    assert result.returncode in (0, 1), result.stdout + result.stderr
    found: dict[str, set[str]] = {}
    for case in ET.parse(report).iter("testcase"):
        test, _, name = case.attrib["name"].rstrip("]").partition("[")
        found.setdefault(name, set())
        if case.find("failure") is not None or case.find("error") is not None:
            found[name].add(test)
    return found


@pytest.mark.parametrize("name", ["demo_pipeline", "only_readme"])
def test_a_scaffolded_pipeline_passes(failures, name):
    assert failures[name] == set()


@pytest.mark.parametrize("break_it", BROKEN, ids=lambda broken: broken.__name__)
def test_a_broken_copy_fails_for_the_right_reason(failures, break_it):
    assert failures[break_it.__name__] == BROKEN[break_it]


def test_a_scaffolded_pipelines_own_tests_pass(root):
    result = subprocess.run(
        ["pytest", "-q", "-p", "shared.testing", "pipelines/demo_pipeline/tests"],
        cwd=root,
        env=os.environ | {"PYTHONPATH": f"{root}:{ROOT}"},
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stdout


def test_a_scaffolded_schedule_is_right_apart_from_its_name(root):
    file = root / ".github/workflows/schedule-demo_pipeline.yml"
    workflow = yaml.load(file.read_text(), yaml.BaseLoader)
    assert schedule_problems(file.name, workflow) == ["there's no pipeline called demo_pipeline"]
    assert set(workflow["on"]) == {"workflow_dispatch"}, "launch-pipeline adds the schedule later"


def test_adding_a_part_again_changes_nothing(tmp_path):
    new_pipeline.add("demo", "ingest", tmp_path)
    file = tmp_path / "pipelines/demo/ingest/pipeline.py"
    file.write_text("changed")
    new_pipeline.add("demo", "ingest", tmp_path)
    assert file.read_text() == "changed"


@pytest.mark.parametrize("name", ["Demo", "demo__x", "demo-x", "_demo", "1demo", "../x", "shared"])
def test_bad_names_are_refused(name):
    with pytest.raises(SystemExit):
        new_pipeline.main([name, "--add", "readme"])


GOOD = """---
status: building
---

# demo

## Intent

**Purpose:** list items

**Sources:**
- a file

**Schedule:** Mondays at 12:17 UTC

**Business questions:**
- Which items are there?

## Data ingest

Loads the items.

**Business rules** (apply to every table):
- Reload everything

### src__items
- **Grain:** one row per item
- **Upstream:** a file
- **Downstream:** to be decided
- **Business rules:**
  - Stop below 10 rows
"""


LIMITS = "**Limits of the source:**\n- It only has the latest version\n"
RULES = "**Business rules** (apply to every table):\n- Reload everything\n"


def test_data_ingest_can_end_its_introduction_with_limits():
    readme = helpers.parse_readme(GOOD.replace(RULES, f"{RULES}\n{LIMITS}"), "demo")
    assert readme.problems == []
    assert list(readme.entries["Data ingest"]) == ["src__items"]


@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        ("## Data ingest", f"{LIMITS}\n## Data ingest", "Intent should have"),
        (RULES, f"{LIMITS}\n{RULES}", "after the business rules"),
        (RULES, LIMITS, "after the sentence, write"),
        (RULES, f"{RULES}\n**Limits of the source:**\n", "then only a list"),
        (RULES, f"{RULES}\n{LIMITS}\nMore text.\n", "then only a list"),
    ],
)
def test_limits_in_the_wrong_place_or_format_are_explained(old, new, message):
    assert old in GOOD
    problems = helpers.parse_readme(GOOD.replace(old, new, 1), "demo").problems
    assert any(message in problem for problem in problems), problems


def test_limits_only_belong_in_data_ingest():
    rules = "- Keep every item\n"
    later = AFTER_INGEST.replace(rules, f"{rules}\n{LIMITS}")
    problems = helpers.parse_readme(GOOD + later, "demo").problems
    assert problems == ["Data transform: 'Limits of the source' belongs in Data ingest"]


def test_a_readme_can_have_open_questions():
    draft = GOOD.replace("# demo\n", f"# demo\n\n{helpers.PROPOSED} Nobody has been asked.\n")
    draft = draft.replace("Reload everything", "Reload everything (T1)") + QUESTIONS
    readme = helpers.parse_readme(draft, "demo")
    assert readme.problems == []
    assert readme.entries["Data ingest"]["src__items"]["Business rules"] == "- Stop below 10 rows"
    built = helpers.parse_readme(draft.replace("building", "built"), "demo").problems
    assert "A built pipeline can't have open questions" in built


@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        ("status: building", "status: done", "Start with three lines"),
        ("# demo", "# other", 'The title should be "# demo"'),
        ("## Intent", "Approved.\n\n## Intent", "Only a note starting"),
        ("**Schedule:** Mondays at 12:17 UTC\n", "", "Intent should have"),
        ("**Purpose:** list items", "**Purpose:**", "Purpose is empty"),
        ("Loads the items.", "", "start with a sentence"),
        ("- Reload everything", "", "after the sentence, write"),
        ("### src__items", "### items", "items should start with"),
        ("- **Upstream:** a file\n", "", "write these lines, in order"),
        ("- **Upstream:** a file", "- **Upstream:**", "Upstream is empty"),
        ("## Data ingest", "## Ingest", "The sections should be"),
        ("list items", "TODO: why", "Fill in every TODO"),
        ("Reload everything", "Reload everything (T1)", "(T1) has no question"),
    ],
)
def test_a_readme_in_the_wrong_format_is_explained(old, new, message):
    assert helpers.parse_readme(GOOD, "demo").problems == []
    assert old in GOOD
    problems = helpers.parse_readme(GOOD.replace(old, new, 1), "demo").problems
    assert any(message in problem for problem in problems), problems


def test_the_examples_in_the_standards_follow_the_format():
    docs = ROOT / "standards/docs"
    example = (docs / "pipeline.md").read_text().split("```\n")[3]
    assert helpers.parse_readme(example, "coverage_policies").problems == []
    questions = (docs / "process.md").read_text().split("```\n")[1]
    assert helpers.parse_readme(f"{GOOD}\n{questions}", "demo").problems == []


def test_groups_and_nested_lists_belong_to_their_entry():
    entries = {"src__studies": {}, "src__studies__arms": {}, "mrt__eligibility": {}}
    assert helpers.entry_for("src__studies__conditions", entries) == "src__studies"
    assert helpers.entry_for("src__studies__arms__names", entries) == "src__studies__arms"
    assert helpers.entry_for("mrt__eligibility__criteria", entries) == "mrt__eligibility"
    assert helpers.entry_for("mrt__eligibility_old", entries) == "mrt__eligibility_old"
