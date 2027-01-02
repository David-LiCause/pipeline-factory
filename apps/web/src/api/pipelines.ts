// The list of pipelines, and one pipeline. Mirrors apps/api/src/pipeline_factory_api/contracts/pipelines.py.

import { useQuery } from "@tanstack/react-query"

import { ApiError, apiGet } from "@/lib/api"

export type Step = "ingest" | "transform" | "export"

export interface PipelineSummary {
  name: string // its folder, such as "cms_medicare_ncd"
  purpose: string // plain text, on one line
  status: "building" | "built"
  approved: boolean // false with a "Proposed by AI" note or open questions in the README
  steps_built: Step[] // in order
}

export interface GraphNode {
  id: string // unique in the graph, such as "ingest:src__ncd_trkg"
  label: string // plain text
  kind: "source" | Step | "destination"
}

/** Data moves from one node to another. Both are node IDs. */
export interface GraphEdge {
  source: string
  target: string
}

export interface Graph {
  nodes: GraphNode[] // sources first, then each step in order, then destinations
  edges: GraphEdge[]
}

export interface PipelineDetail extends PipelineSummary {
  schedule: string // as the README has it, on one line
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
