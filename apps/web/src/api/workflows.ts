// Workflows tab contracts: mirror apps/api/src/pipeline_factory_api/contracts/workflows.py.

import { useQuery } from "@tanstack/react-query"

import { apiGet } from "@/lib/api"

export interface WorkflowSummary {
  id: string // graph id in langgraph.json
  project: string // folder under workflows/
  name: string
  description: string
}

export interface WorkflowDetail extends WorkflowSummary {
  readme: string // Markdown
  graph_mermaid: string // "" if the graph can't be loaded
}

export function useWorkflows() {
  return useQuery({
    queryKey: ["workflows"],
    queryFn: () => apiGet<WorkflowSummary[]>("/workflows"),
  })
}

export function useWorkflow(workflowId: string | undefined) {
  return useQuery({
    queryKey: ["workflows", workflowId],
    queryFn: () => apiGet<WorkflowDetail>(`/workflows/${workflowId}`),
    enabled: !!workflowId,
  })
}
