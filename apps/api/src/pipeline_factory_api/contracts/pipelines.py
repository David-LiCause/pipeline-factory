"""What the pipeline routes return. Mirrored in `apps/web/src/api/pipelines.ts`."""

from typing import Literal

from pydantic import BaseModel

Step = Literal["ingest", "transform", "export"]


class PipelineSummary(BaseModel):
    name: str  # its folder, such as "cms_medicare_ncd"
    purpose: str  # plain text, on one line
    in_progress: bool  # a step that the README plans has no code yet
    approved: bool  # False with a "Proposed by AI" note or open questions in the README
    steps_built: list[Step]  # in order


class GraphNode(BaseModel):
    id: str  # unique in the graph, such as "ingest:src__ncd_trkg"
    label: str  # plain text. For a table or export in the README, the name of its entry
    # "intermediate" is a stg or int model: part of transform, but only in the code
    kind: Literal["source", "ingest", "intermediate", "transform", "export", "destination"]


class GraphEdge(BaseModel):
    """Data moves from one node to another. Both are node IDs."""

    source: str
    target: str


class Graph(BaseModel):
    nodes: list[GraphNode]  # in the order of `kind`
    edges: list[GraphEdge]


class PipelineDetail(PipelineSummary):
    readme: str  # Markdown, without its header block. It still has the title and the note under it
    graph: Graph
