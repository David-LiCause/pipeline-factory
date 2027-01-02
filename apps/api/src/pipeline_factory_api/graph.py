"""Works out a pipeline's data flow from the Upstream and Downstream lines of its README.

The stg and int models come from the dbt code instead, because READMEs leave them out.
"""

from typing import get_args

from pipeline_factory_api.contracts.pipelines import Graph, GraphEdge, GraphNode, Step
from shared.readme import Readme, entry_for, split_names

NOT_A_NAME = {"", "none", "to be decided"}
# AI decides on these models, so READMEs leave them out.
INTERMEDIATE = ("stg__", "int__")


def build(readme: Readme, models: dict[str, set[str]] | None = None) -> Graph:
    """Connect each table and export to what its entry says it reads and feeds.

    `models` is what each dbt model reads, from models.py.

    There's one edge between two nodes, whether one of their entries mentions the other or both do.
    """
    sources: dict[str, GraphNode] = {}
    destinations: dict[str, GraphNode] = {}
    entries: list[tuple[GraphNode, dict[str, str]]] = []
    for step in get_args(Step):
        for name, fields in readme.tables(f"Data {step}").items():
            entries.append((new_node(step, name), fields))
    tables = {node.label: node for node, _ in entries if node.kind != "export"}
    exports = {f"{node.label} export": node for node, _ in entries if node.kind == "export"}

    def named(line: str, kind: str, others: dict[str, GraphNode]) -> list[GraphNode]:
        """The nodes a line names. What isn't in the README becomes one node, kept in `others`."""
        found, rest = [], []
        for name in split_names(" ".join(line.split())):
            if node := (tables | exports).get(entry_for(name, tables)):
                found.append(node)
            elif name.lower() not in NOT_A_NAME and not name.startswith(INTERMEDIATE):
                rest.append(name)
        if rest:  # not one node for each, because the name of a source can have commas
            node = new_node(kind, ", ".join(rest).replace("`", ""))
            found.append(others.setdefault(node.id, node))
        return found

    edges: dict[tuple[str, str], None] = {}  # a dict, because a set doesn't keep the order
    for node, fields in entries:
        for source in named(fields.get("Upstream", ""), "source", sources):
            edges[source.id, node.id] = None
        for target in named(fields.get("Downstream", ""), "destination", destinations):
            edges[node.id, target.id] = None

    intermediate = add_intermediate(models or {}, tables, edges)
    steps = [node for node, _ in entries]
    return Graph(
        nodes=[
            *sources.values(),
            *(node for node in steps if node.kind == "ingest"),
            *intermediate,
            *(node for node in steps if node.kind != "ingest"),
            *destinations.values(),
        ],
        # A group of tables can name one of its own.
        edges=[GraphEdge(source=a, target=b) for a, b in edges if a != b],
    )


def add_intermediate(
    models: dict[str, set[str]],
    tables: dict[str, GraphNode],
    edges: dict[tuple[str, str], None],
) -> list[GraphNode]:
    """Put the stg and int models between the tables they connect, and return their nodes.

    An edge from the README goes if the code only connects its two tables through these models.
    """
    between = {
        name: new_node("intermediate", name)
        for prefix in INTERMEDIATE  # stg before int
        for name in models
        if name.startswith(prefix)
    }
    ids = {node.id for node in between.values()}
    parents: dict[str, dict[str, None]] = {}
    for name, reads in models.items():
        if child := between.get(name) or tables.get(entry_for(name, tables)):
            found = [between.get(read) or tables.get(entry_for(read, tables)) for read in reads]
            # None is a table that neither has, such as dlt's own.
            parents.setdefault(child.id, {}).update(
                dict.fromkeys(sorted(node.id for node in found if node))
            )

    def behind(node: str) -> set[str]:
        """The tables that reach a node through intermediate models only."""
        reached, todo = set(), [parent for parent in parents.get(node, {}) if parent in ids]
        seen = set(todo)
        while todo:
            for parent in parents.get(todo.pop(), {}):
                if parent not in ids:
                    reached.add(parent)
                elif parent not in seen:
                    seen.add(parent)
                    todo.append(parent)
        return reached

    for child, direct in parents.items():
        if child not in ids:
            for table in behind(child) - direct.keys():
                edges.pop((table, child), None)
        edges.update({(parent, child): None for parent in direct if ids & {parent, child}})
    return list(between.values())


def new_node(kind: str, label: str) -> GraphNode:
    return GraphNode(id=f"{kind}:{label}", label=label, kind=kind)
