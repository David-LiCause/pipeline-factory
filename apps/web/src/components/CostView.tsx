// The Cost metrics tab: what each step of one run cost, and 1, 10 and 100 runs in total. Only the cost
// of 1 is measured; the others multiply it. A run with a failed step, or one without a cost, has no
// total, because it would look complete.

import type { ReactNode } from "react"

import { useMetrics, type CostRun, type StepCost } from "@/api/metrics"
import type { Step } from "@/api/pipelines"
import { useRunControls } from "@/components/RunControls"
import { ErrorText, GitHubRunLink, Notice, Quiet, ResultsHead, Status, WarnText } from "@/components/ui"
import { capitalized, dateTime, dollars } from "@/lib/format"
import { cx } from "@/lib/utils"

const VOLUMES = [1, 10, 100]

export function CostView({ name }: { name: string }) {
  const metrics = useMetrics(name)
  const cost = metrics.data?.cost
  const controls = useRunControls({
    name,
    check: "cost",
    label: "Run in dev",
    confirm:
      "This runs the whole pipeline in dev, on GitHub Actions. It can cost money, and all queries share a limit of about 30 GiB a day.",
    canRun: !metrics.data?.problem && !!metrics.data?.can_run.includes("cost"),
    loading: metrics.isFetching,
    lastSavedAt: cost?.last_saved_at,
  })
  if (metrics.isPending) return <div className="pt-6"><Quiet>Loading the cost…</Quiet></div>
  if (metrics.error) return <div className="pt-6"><ErrorText>{metrics.error.message}</ErrorText></div>

  const run = cost?.run
  return (
    <section aria-labelledby="results-title" className="max-w-5xl">
      <ResultsHead
        title="Cost per run"
        intro="What BigQuery charged for this pipeline's queries. Storage, GitHub and Supabase aren't included."
        button={controls.button}
        note={run?.env === "prd" ? "Always uses dev, so it won't change the prd results below." : "Always uses dev."}
      />
      {controls.panel}
      {metrics.data.problem && <Notice title="Cost can't be shown">{metrics.data.problem}</Notice>}
      {cost && !run && <Notice title="Not measured yet">Each run on GitHub Actions saves what it cost.</Notice>}
      {run && (
        <>
          <CostTable run={run} />
          {run.total_usd === null && <WarnText>There's no total, because {problems(run)}.</WarnText>}
          <p className="mt-3 max-w-[75ch] text-detail text-quiet">
            Measured in {run.env}, in one run on {dateTime(run.started_at)}. {run.actions_url && <GitHubRunLink url={run.actions_url} />}
          </p>
          <p className="mt-1 max-w-[75ch] text-detail text-quiet">
            10 and 100 runs are estimates: the cost of 1, multiplied.
            {run.full_run && " This run reloaded everything, so a normal run may cost less."}
          </p>
          {cost.newer && (
            <WarnText>
              A newer run in {cost.newer.env}, on {dateTime(cost.newer.started_at)}, isn't shown because {problems(cost.newer)}.{" "}
              {cost.newer.actions_url && <GitHubRunLink url={cost.newer.actions_url} />}
            </WarnText>
          )}
        </>
      )}
    </section>
  )
}

/** Why a run has no total, such as "transform failed and export has no saved result". */
function problems({ steps, missing }: CostRun): string {
  const found = [
    ...steps.filter((s) => s.status === "failed").map((s) => `${s.step} failed`),
    ...steps.filter((s) => s.status === "passed" && s.cost_usd === null).map((s) => `the cost of ${s.step} is unknown`),
    ...missing.map((step) => `${step} has no saved result`),
  ]
  return new Intl.ListFormat("en-US").format(found)
}

// On phones each row becomes a small list, with the column's name beside each value. The roles keep
// it a table for screen readers there.
const rowClass = "max-sm:block max-sm:border-b max-sm:border-rule max-sm:py-3"
const cellClass =
  "py-3.5 pr-6 align-top font-normal last:pr-0 sm:border-b sm:border-rule max-sm:grid max-sm:grid-cols-[8.5rem_1fr] max-sm:gap-2 max-sm:py-1 max-sm:pr-0"

function CostTable({ run }: { run: CostRun }) {
  const head = "border-b border-rule py-2.5 pr-6 align-bottom font-medium text-quiet last:pr-0"
  const order: Step[] = ["ingest", "transform", "export"]
  const rows = order.filter((step) => run.missing.includes(step) || run.steps.some((s) => s.step === step))
  return (
    <table role="table" aria-labelledby="results-title" className="w-full border-collapse text-left text-detail tabular-nums max-sm:block">
      <thead role="rowgroup" className="max-sm:sr-only">
        <tr role="row">
          <th role="columnheader" scope="col" className={head}>Step</th>
          {VOLUMES.map((n) => <th role="columnheader" key={n} scope="col" className={cx(head, "text-right")}>{volumeLabel(n)}</th>)}
          <th role="columnheader" scope="col" className={cx(head, "text-right")}>Target for 1 run</th>
        </tr>
      </thead>
      <tbody role="rowgroup" className="max-sm:block">
        {rows.map((step) => <StepRow key={step} step={step} result={run.steps.find((s) => s.step === step)} />)}
        <Row label="Total" usd={run.total_usd} unknown="No total" strong />
      </tbody>
    </table>
  )
}

function StepRow({ step, result }: { step: Step; result?: StepCost }) {
  const failed = result?.status === "failed"
  return (
    <Row
      label={capitalized(step)}
      usd={result?.cost_usd ?? null}
      unknown={result ? "Unknown" : "No result"}
      // A failed step may have stopped early, so its cost says nothing about other runs.
      estimate={!failed}
      detail={failed && <Status status="fail">Failed</Status>}
    />
  )
}

function Row({
  label,
  usd,
  unknown,
  estimate = true,
  strong = false,
  detail,
}: {
  label: string
  usd: number | null
  unknown: string // what to say without a cost
  estimate?: boolean
  strong?: boolean
  detail?: ReactNode
}) {
  return (
    <tr role="row" className={rowClass}>
      <th role="rowheader" scope="row" className={cellClass}>
        <PhoneLabel>Step</PhoneLabel>
        <span className="font-medium">{label}</span>
      </th>
      {VOLUMES.map((n) => (
        <td role="cell" key={n} className={cx(cellClass, "sm:text-right")}>
          <PhoneLabel>{volumeLabel(n)}</PhoneLabel>
          <span className="flex flex-col gap-0.5 sm:items-end">
            {usd !== null && (n === 1 || estimate) ? (
              <span className={cx(n === 1 && strong && "text-[20px]/6 font-medium")}>{dollars(usd * n)}</span>
            ) : (
              <span className="text-quiet">{n === 1 ? unknown : <><span aria-hidden>–</span><span className="sr-only">No estimate</span></>}</span>
            )}
            {n === 1 && detail}
          </span>
        </td>
      ))}
      <td role="cell" className={cx(cellClass, "text-quiet sm:text-right")}>
        <PhoneLabel>Target for 1 run</PhoneLabel>
        <span>No target yet</span>
      </td>
    </tr>
  )
}

function PhoneLabel({ children }: { children: ReactNode }) {
  return <span aria-hidden className="text-quiet sm:hidden">{children}</span>
}

function volumeLabel(n: number): string {
  return n === 1 ? "1 run" : `${n} runs (estimate)`
}
