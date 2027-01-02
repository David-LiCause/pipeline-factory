"""The data flow graph, for the real pipelines and for the cases that the rules cover."""

import re

import pytest
from pipeline_factory_api import graph
from pipeline_factory_api.models import read_models

from shared import dbt
from shared.readme import parse_readme
from shared.settings import ROOT

READMES = sorted((ROOT / "pipelines").glob("*/README.md"))
ORDER = ["source", "ingest", "intermediate", "transform", "export", "destination"]
STEPS = ["ingest", "transform", "export"]


def draw(
    text: str, models: dict[str, set[str]] | None = None
) -> tuple[dict[str, list[str]], set[tuple[str, str]]]:
    """The labels of each kind of node, and the labels that each edge connects."""
    result = graph.build(parse_readme(text, "demo"), models)
    labels = {node.id: node.label for node in result.nodes}
    assert len(labels) == len(result.nodes), "two nodes have the same ID"
    kinds = [node.kind for node in result.nodes]
    assert kinds == sorted(kinds, key=ORDER.index)
    edges = [(edge.source, edge.target) for edge in result.edges]
    assert len(edges) == len(set(edges)), "an edge is there twice"
    nodes = {kind: [n.label for n in result.nodes if n.kind == kind] for kind in ORDER}
    return nodes, {(labels[source], labels[target]) for source, target in edges}


def step(name: str, *entries: tuple[str, str, str]) -> str:
    """A Data section of a README, with the name, Upstream and Downstream of each entry."""
    lines = [f"## Data {name}", "A sentence."]
    for entry, upstream, downstream in entries:
        lines += [f"### {entry}", f"- **Upstream:** {upstream}", f"- **Downstream:** {downstream}"]
    return "\n".join([*lines, ""])


# The real pipelines. What to expect comes from reading the README's lines one by one, not from the
# parser, so these still hold when a README changes.


def line(entry: str, label: str) -> str:
    """One labeled line of an entry, without a mark such as (T1)."""
    found = re.search(rf"^- \*\*{label}:\*\* (.*?)(?=^- |\Z)", entry, re.M | re.S)
    return re.sub(r" \([A-Z]\d+\)$", "", " ".join(found[1].split()))


def written(text: str) -> dict[str, dict[str, tuple[str, str]]]:
    """For each step, its entries with their Upstream and Downstream lines."""
    found = {}
    for name in STEPS:
        section = re.search(rf"^## Data {name}\n(.*?)(?=^## |\Z)", text, re.M | re.S)
        parts = re.split(r"^### ", section[1] if section else "", flags=re.M)[1:]
        found[name] = {
            part.splitlines()[0]: (line(part, "Upstream"), line(part, "Downstream"))
            for part in parts
        }
    return found


@pytest.mark.parametrize("file", READMES, ids=lambda file: file.parent.name)
def test_the_graph_of_each_pipeline_matches_its_readme(file):
    text = file.read_text()
    nodes, edges = draw(text)
    entries = written(text)
    assert {name: nodes[name] for name in STEPS} == {name: [*entries[name]] for name in STEPS}

    names = {*entries["ingest"], *entries["transform"]}
    names |= {f"{name} export" for name in entries["export"]}
    expected, ends = set(), {"source": set(), "destination": set()}
    for entry, lines in (pair for found in entries.values() for pair in found.items()):
        for said, kind in zip(lines, ends, strict=True):
            if said in ("none", "to be decided"):
                continue
            others = [name.removesuffix(" export") for name in said.split(", ") if name in names]
            rest = ", ".join(name for name in said.split(", ") if name not in names)
            if rest:  # one source or destination, even if it has commas
                others.append(rest.replace("`", ""))
                ends[kind].add(others[-1])
            expected |= {(other, entry) if kind == "source" else (entry, other) for other in others}
    assert edges == expected
    assert {kind: set(nodes[kind]) for kind in ends} == ends


# Made-up ones, for each rule.


def test_the_example_in_the_standards():
    example = (ROOT / "standards/docs/pipeline.md").read_text().split("```\n")[3]
    nodes, edges = draw(example)
    assert nodes == {
        "source": ["CMS policy file"],
        "ingest": ["src__policies"],
        "intermediate": [],
        "transform": ["mrt__policies"],
        "export": ["policy_list"],
        "destination": ["a CSV file in the bucket"],
    }
    assert edges == {
        ("CMS policy file", "src__policies"),
        ("src__policies", "mrt__policies"),
        ("mrt__policies", "policy_list"),
        ("policy_list", "a CSV file in the bucket"),
    }


def test_a_pipeline_with_only_ingest():
    nodes, edges = draw(
        step(
            "ingest",
            ("src__a", "files for a, b and c, latest and older copies", "to be decided"),
            ("src__b", "an API", "none"),
            ("src__c", "an API", "To be decided."),
        )
    )
    # A source with commas is one source, and one that two tables share is there once.
    source = "files for a, b and c, latest and older copies"
    assert nodes == {
        "source": [source, "an API"],
        "ingest": ["src__a", "src__b", "src__c"],
        "intermediate": [],
        "transform": [],
        "export": [],
        "destination": [],
    }
    assert edges == {(source, "src__a"), ("an API", "src__b"), ("an API", "src__c")}


def test_a_link_that_only_one_end_mentions_is_drawn():
    text = step("ingest", ("src__a", "none", "mrt__b"), ("src__b", "none", "to be decided"))
    text += step("transform", ("mrt__a", "src__a, src__b", "none"), ("mrt__b", "mrt__a", "none"))
    assert draw(text)[1] == {
        ("src__a", "mrt__b"),
        ("src__a", "mrt__a"),
        ("src__b", "mrt__a"),
        ("mrt__a", "mrt__b"),
    }


def test_a_readme_that_names_intermediate_models_does_not_add_them():
    text = step("ingest", ("src__a", "a file", "stg__a")) + step(
        "transform", ("mrt__a", "src__a, int__a", "none")
    )
    nodes, edges = draw(text)
    assert edges == {("a file", "src__a"), ("src__a", "mrt__a")}
    assert nodes["source"] == ["a file"] and nodes["destination"] == []


def test_tables_in_a_group_or_list_belong_to_their_entry():
    text = step("ingest", ("src__studies", "an API", "mrt__rules__ages")) + step(
        "transform", ("mrt__rules", "src__studies__arms, mrt__rules__ages", "none")
    )
    assert draw(text)[1] == {("an API", "src__studies"), ("src__studies", "mrt__rules")}


def test_a_line_can_name_a_table_and_something_else():
    text = step("ingest", ("src__a", "a file", "none"))
    text += step("transform", ("mrt__a", "`src__a`, a list of codes, by hand", "a dashboard"))
    assert draw(text)[1] == {
        ("a file", "src__a"),
        ("src__a", "mrt__a"),
        ("a list of codes, by hand", "mrt__a"),
        ("mrt__a", "a dashboard"),
    }


def test_an_export_can_have_the_same_name_as_its_destination():
    text = step("transform", ("mrt__a", "none", "items export")) + step(
        "export", ("items", "mrt__a", "the `items` table in Supabase")
    )
    nodes, edges = draw(text)
    assert edges == {("mrt__a", "items"), ("items", "the items table in Supabase")}
    assert nodes["export"] == ["items"]


def test_a_line_that_wraps_is_read_to_its_end():
    text = step("ingest", ("src__a", "a file,\n  and an API", "mrt__a,\n  mrt__b"))
    text += step("transform", ("mrt__a", "src__a", "none"), ("mrt__b", "src__a", "none"))
    assert draw(text)[1] == {
        ("a file, and an API", "src__a"),
        ("src__a", "mrt__a"),
        ("src__a", "mrt__b"),
    }


# The intermediate tables, which come from the dbt code.


@pytest.mark.parametrize("file", READMES, ids=lambda file: file.parent.name)
def test_intermediate_tables_match_dbt(file):
    transform = file.parent / "transform"
    models = read_models(transform)
    if not (transform / "dbt_project.yml").exists():
        assert models == {}
        return
    found = dbt.manifest(transform)
    nodes = found["nodes"] | found["sources"]
    expected = {
        node["name"]: {nodes[key]["name"] for key in node["depends_on"]["nodes"]}
        for node in found["nodes"].values()
        if node["resource_type"] in ("model", "snapshot")
    }
    assert models == expected

    shown, edges = draw(file.read_text(), models)
    assert set(shown["intermediate"]) == {m for m in expected if m.startswith(("stg__", "int__"))}
    for name in shown["intermediate"]:
        assert any(target == name for _, target in edges), f"nothing feeds {name}"
        assert any(source == name for source, _ in edges), f"{name} feeds nothing"


CHAIN = step("ingest", ("src__a", "a file", "mrt__a, mrt__b"), ("src__b", "a file", "mrt__a"))
CHAIN += step("transform", ("mrt__a", "src__a, src__b", "none"), ("mrt__b", "src__a", "none"))


def test_intermediate_tables_replace_the_edges_that_skip_them():
    models = {
        "stg__a": {"src__a__items", "_dlt_loads"},  # a list in src__a, and dlt's own table
        "int__a": {"stg__a"},
        "mrt__a": {"int__a", "src__b"},
        "mrt__b": {"src__a", "stg__a"},
    }
    nodes, edges = draw(CHAIN, models)
    assert nodes["intermediate"] == ["stg__a", "int__a"]
    assert edges == {
        ("a file", "src__a"),
        ("a file", "src__b"),
        ("src__a", "stg__a"),
        ("stg__a", "int__a"),
        ("int__a", "mrt__a"),
        ("src__b", "mrt__a"),
        ("stg__a", "mrt__b"),
        ("src__a", "mrt__b"),  # the code reads it directly too
    }


def test_edges_stay_for_tables_that_have_no_code_yet():
    nodes, edges = draw(CHAIN, {"stg__a": {"src__a"}, "mrt__b": {"stg__a"}})
    assert {("src__a", "mrt__a"), ("src__b", "mrt__a")} <= edges
    assert ("src__a", "mrt__b") not in edges


def test_only_calls_that_dbt_runs_count(tmp_path):
    (tmp_path / "models/stg").mkdir(parents=True)
    (tmp_path / "models/stg/stg__a.sql").write_text(
        "{# {{ ref('old') }} #}\n-- ref('said')\n"
        "select * from {{ source('demo', \"src__a\") }} join {{ ref( 'stg__b' ) }}"
    )
    assert read_models(tmp_path) == {"stg__a": {"src__a", "stg__b"}}
