"""Works out a pipeline's data flow from the Upstream and Downstream lines of its README."""

from typing import get_args

from pipeline_factory_api.contracts.pipelines import Graph, GraphEdge, GraphNode, Step
from shared.readme import Readme, entry_for, split_names

NOT_A_NAME = {"", "none", "to be decided"}
# AI decides on these models, so READMEs leave them out.
HIDDEN = ("stg__", "int__")


def build(readme: Readme) -> Graph:
    """Connect each table and export to what its entry says it reads and feeds.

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
            elif name.lower() not in NOT_A_NAME and not name.startswith(HIDDEN):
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

    return Graph(
        nodes=[*sources.values(), *(node for node, _ in entries), *destinations.values()],
        # A group of tables can name one of its own.
        edges=[GraphEdge(source=a, target=b) for a, b in edges if a != b],
    )


def new_node(kind: str, label: str) -> GraphNode:
    return GraphNode(id=f"{kind}:{label}", label=label, kind=kind)
