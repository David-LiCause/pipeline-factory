"""The shape of each dbt project, and how it matches the README. See standards/docs/transform.md."""

import helpers
import pytest

from shared import dbt, metrics

every_transform = pytest.mark.parametrize("name", helpers.pipelines("transform"))
# Until a pipeline is built, its README can be ahead of its code.
built = pytest.mark.parametrize(
    "name",
    [name for name in helpers.pipelines("transform") if helpers.readme(name).status == "built"],
)


def models(name: str) -> dict[str, dict]:
    """The project's own models and snapshots, by name."""
    nodes = metrics.built_models(helpers.manifest(name)).values()
    return {node["name"]: node for node in nodes}


@every_transform
def test_the_prefix_of_each_model_matches_its_folder(name):
    for model, node in models(name).items():
        folder = node["original_file_path"].split("/")[-2]
        prefix = "snp" if node["resource_type"] == "snapshot" else folder
        assert model.startswith(f"{prefix}__"), f"{model} is in {folder}/"


@every_transform
def test_every_model_goes_in_the_pipelines_own_dataset(name):
    assert {node["schema"] for node in models(name).values()} <= {f"{name}__dev"}
    sources = helpers.manifest(name)["sources"].values()
    assert {source["schema"] for source in sources} <= {f"{name}__dev"}


@every_transform
def test_source_tables_start_with_src(name):
    names = [source["name"] for source in helpers.manifest(name)["sources"].values()]
    assert [table for table in names if not table.startswith(("src__", "_dlt"))] == []


@every_transform
def test_every_mart_has_a_description(name):
    marts = {model: node for model, node in models(name).items() if model.startswith("mrt__")}
    assert [model for model, node in marts.items() if not node["description"].strip()] == []


@every_transform
def test_every_model_has_a_tested_key(name):
    with_keys = metrics.models_with_keys(helpers.manifest(name))
    missing = [model for model, node in models(name).items() if node["unique_id"] not in with_keys]
    assert missing == [], "Test one column, or one set of columns, as unique and not null"


@every_transform
def test_writing_to_prd_is_refused(name, monkeypatch):
    """dbt ignores generate_schema_name in packages, so each project needs its own."""
    macro = helpers.manifest(name)["macros"].get(f"macro.{name}.generate_schema_name", {})
    assert "shared.dataset_name()" in macro.get("macro_sql", ""), (
        "generate_schema_name should call shared.dataset_name()"
    )
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    with pytest.raises(RuntimeError, match="Refusing to use prd"):
        dbt.manifest(helpers.PIPELINES_ROOT / name / "transform", target="prd")


@built
def test_the_readme_lists_what_was_built(name):
    entries = helpers.readme(name).tables("Data transform")
    marts = [model for model in models(name) if model.startswith(("mrt__", "snp__"))]
    assert {helpers.entry_for(model, entries) for model in marts} == entries.keys()
    for model in marts:
        entry = helpers.entry_for(model, entries)
        if entry != model:  # a group, whose entry has to give each table's grain
            assert model in entries[entry]["Grain"], f"{entry}: Grain should name {model}"


@built
def test_upstream_matches_dbt(name):
    entries = helpers.readme(name).tables("Data transform")
    said = {entry: helpers.listed(fields["Upstream"]) for entry, fields in entries.items()}
    assert said == helpers.lineage(name), "The README is on the left, and dbt is on the right"


@built
def test_downstream_matches_dbt(name):
    readme = helpers.readme(name)
    entries = readme.tables("Data ingest") | readme.tables("Data transform")
    expected = {entry: set() for entry in entries}
    for entry, parents in helpers.lineage(name).items():
        for parent in parents:
            expected.setdefault(parent, set()).add(entry)
    said = {
        # Exports are compared in test_pipeline.py, because dbt doesn't know about them.
        entry: {x for x in helpers.listed(fields["Downstream"]) if not x.endswith(" export")}
        for entry, fields in entries.items()
    }
    assert said == expected, "The README is on the left, and dbt is on the right"
