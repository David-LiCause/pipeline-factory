// The list of pipelines, and one pipeline. Mirrors apps/api/src/pipeline_factory_api/contracts/pipelines.py.

import { useQuery } from "@tanstack/react-query"

import { ApiError, apiGet } from "@/lib/api"

export type Step = "ingest" | "transform" | "export"

export interface PipelineSummary {
  name: string // its folder, such as "cms_medicare_ncd"
  purpose: string // plain text, on one line
  in_progress: boolean // a step that the README plans has no code yet
  approved: boolean // false with a "Proposed by AI" note or open questions in the README
  steps_built: Step[] // in order
}

export interface GraphNode {
  id: string // unique in the graph, such as "ingest:src__ncd_trkg"
  label: string // plain text
  // "intermediate" is a stg or int model: part of transform, but only in the code
  kind: "source" | Step | "intermediate" | "destination"
}

/** Data moves from one node to another. Both are node IDs. */
export interface GraphEdge {
  source: string
  target: string
}

export interface Graph {
  nodes: GraphNode[] // in the order source, ingest, intermediate, transform, export, destination
  edges: GraphEdge[]
}

export interface PipelineDetail extends PipelineSummary {
  readme: string // Markdown, without its header block. It still has the title and the note under it
  graph: Graph
}

export function usePipelines() {
  return useQuery({
    queryKey: ["pipelines"],
    queryFn: () => apiGet<PipelineSummary[]>("/pipelines"),
  })
}

export function usePipeline(name: string) {
  return useQuery({
    queryKey: ["pipelines", name],
    queryFn: () => apiGet<PipelineDetail>(`/pipelines/${encodeURIComponent(name)}`),
    // Asking again won't find a pipeline that doesn't exist.
    retry: (failures, error) => failures < 1 && !isNotFound(error),
  })
}

export function isNotFound(error: Error | null): boolean {
  return error instanceof ApiError && error.status === 404
}
