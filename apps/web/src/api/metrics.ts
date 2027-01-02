// A pipeline's saved results, and the hook that starts and follows a run.
// Mirrors apps/api/src/pipeline_factory_api/contracts/metrics.py.

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useEffect, useRef } from "react"

import type { Step } from "@/api/pipelines"
import { apiGet, apiPost } from "@/lib/api"

export type Check = "cost" | "coverage" // what a run button measures

export interface StepCost {
  step: Step
  status: "passed" | "failed"
  cost_usd: number | null // 0 if BigQuery billed nothing, null if it couldn't be looked up
}

/** One run on GitHub Actions, with the last result of each step. */
export interface CostRun {
  env: "dev" | "prd"
  started_at: string // ISO datetime
  full_run: boolean // dropped its saved state and redid everything
  actions_url: string | null
  steps: StepCost[] // in order
  missing: Step[] // built, but with no result in this run
  total_usd: number | null // null unless every step passed and has a cost
}

export interface Cost {
  run: CostRun | null // the last complete run or, if there's none, the last run
  newer: CostRun | null // the last run, if it isn't the one above
  last_saved_at: string | null // when the newest result started, in dev or prd
}

/** One run of the whole pipeline in dev. */
export interface IntegrationRun {
  status: "passed" | "failed" | "incomplete" // incomplete: a step has no saved result
  started_at: string // ISO datetime
  actions_url: string | null
  failed: Step[]
  missing: Step[] // built, but with no result in this run
}

export interface Integration {
  run: IntegrationRun | null // the last that passed or failed or, if there's none, the last run
  newer: IntegrationRun | null // the last run, if it isn't the one above
}

export interface TestsRun {
  started_at: string // ISO datetime
  actions_url: string | null
}

export interface CoverageRun extends TestsRun {
  lines_covered: number
  lines_total: number
  tests_passed: number
  tests_failed: number
  models_total: number | null // these three are null without a transform
  models_tested: number | null
  keys_tested: number | null
}

export interface Coverage {
  run: CoverageRun | null // the last run that measured anything
  newer: TestsRun | null // the last run, if it failed before it measured anything
}

export interface Metrics {
  problem: string | null // why the results can't be read. Then the next three are null
  cost: Cost | null
  coverage: Coverage | null
  integration: Integration | null
  can_run: Check[] // which run buttons to show. Always empty on the hosted app
}

export interface GitHubRun {
  id: number
  status: "running" | "completed" // "running" includes waiting to start
  url: string
  started_at: string // ISO datetime
}

const POLL_MS = 5000

const metricsKey = (name: string) => ["pipelines", name, "metrics"]

export function useMetrics(name: string) {
  return useQuery({
    queryKey: metricsKey(name),
    queryFn: () => apiGet<Metrics>(`/pipelines/${encodeURIComponent(name)}/metrics`),
  })
}

/** Starts a run on GitHub Actions and follows it, then reloads the results. */
export function useGitHubRun(name: string, check: Check, enabled: boolean) {
  const queryClient = useQueryClient()
  const path = `/pipelines/${encodeURIComponent(name)}/runs/${check}`
  const runKey = ["github-run", name, check]
  const run = useQuery({
    queryKey: runKey,
    queryFn: () => apiGet<GitHubRun | null>(path),
    enabled,
    refetchInterval: (query) => (query.state.data?.status === "running" ? POLL_MS : false),
  })
  const start = useMutation({
    mutationFn: () => apiPost<GitHubRun>(path),
    onSuccess: (started) => queryClient.setQueryData(runKey, started),
  })

  const running = run.data?.status === "running"
  const wasRunning = useRef(false)
  useEffect(() => {
    if (wasRunning.current && !running) queryClient.invalidateQueries({ queryKey: metricsKey(name) })
    wasRunning.current = running
  }, [running, queryClient, name])

  return { run: run.data, running, starting: start.isPending, start: start.mutate, error: start.error ?? run.error }
}
