"""The shape of a whole pipeline: its name, folders and README. See standards/docs/pipeline.md."""

import importlib
import re

import helpers
import pytest
import yaml

ALLOWED = [
    r"README\.md",
    r"__init__\.py",
    r"(ingest|export)/\w+\.py",
    r"tests/(__init__|test_\w+)\.py",
    r"transform/(dbt_project|packages|package-lock)\.yml",
    r"transform/macros/\w+\.sql",
    r"transform/models/(stg|int|mrt)/\w+\.(sql|yml)",
    r"transform/snapshots/\w+\.yml",
    r"transform/tests/\w+\.sql",
]
SECTION = {"ingest": "Data ingest", "transform": "Data transform", "export": "Data export"}

every_pipeline = pytest.mark.parametrize("name", helpers.pipelines())


@every_pipeline
def test_one_name_is_used_everywhere(name):
    assert re.fullmatch(r"[a-z][a-z0-9]*(_[a-z0-9]+)*", name), (
        "Use lowercase words joined by single underscores"
    )
    for step in ("ingest", "export"):
        if name in helpers.pipelines(step):
            module = importlib.import_module(f"pipelines.{name}.{step}.pipeline")
            assert module.NAME == name
    if name in helpers.pipelines("transform"):
        project = yaml.safe_load(helpers.read(name, "transform/dbt_project.yml"))
        assert project["name"] == name


@every_pipeline
def test_nothing_is_in_an_unexpected_place(name):
    files = [str(path) for path in helpers.files_in(helpers.PIPELINES_ROOT / name)]
    unexpected = [file for file in files if not any(re.fullmatch(p, file) for p in ALLOWED)]
    assert not unexpected, "standards/docs/pipeline.md lists what a pipeline can have"


@every_pipeline
def test_the_readme_follows_the_format(name):
    problems = helpers.readme(name).problems
    assert not problems, "See standards/docs/pipeline.md:\n" + "\n".join(problems)


@every_pipeline
def test_each_step_is_in_the_readme(name):
    readme = helpers.readme(name)
    for step, section in SECTION.items():
        if name in helpers.pipelines(step):
            assert readme.tables(section), f"{step}/ exists, so the README needs {section} entries"
        elif readme.status == "built":
            assert not readme.tables(section), f"The README has {section} entries, but no {step}/"


@every_pipeline
def test_exports_and_marts_agree_about_each_other(name):
    """A mart's Downstream names each export as "<entry> export"."""
    readme = helpers.readme(name)
    if readme.status != "built":
        pytest.skip("only checked once the pipeline is built")
    marts = readme.tables("Data transform")
    said = {
        (mart, item.removesuffix(" export"))
        for mart, fields in marts.items()
        for item in helpers.listed(fields["Downstream"])
        if item.endswith(" export")
    }
    exports = {
        (helpers.entry_for(table, marts), export)
        for export, fields in readme.tables("Data export").items()
        for table in helpers.listed(fields["Upstream"])
    }
    assert said == exports
