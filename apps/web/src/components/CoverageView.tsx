// The Test coverage tab: how much of a pipeline's code its tests cover, from the last results saved on
// main. The results stay up while a run is going.

import type { ReactNode } from "react"

import { useMetrics, type CoverageRun } from "@/api/metrics"
import { useRunControls } from "@/components/RunControls"
import { ErrorText, GitHubRunLink, Notice, Quiet, ResultsHead, Status, WarnText } from "@/components/ui"
import { dateTime } from "@/lib/format"

export function CoverageView({ name }: { name: string }) {
  const metrics = useMetrics(name)
  const coverage = metrics.data?.coverage
  const controls = useRunControls({
    name,
    check: "coverage",
    label: "Run tests",
    canRun: !metrics.data?.problem && !!metrics.data?.can_run.includes("coverage"),
    loading: metrics.isFetching,
    lastSavedAt: (coverage?.newer ?? coverage?.run)?.started_at,
  })
  if (metrics.isPending) return <div className="pt-6"><Quiet>Loading the test coverage…</Quiet></div>
  if (metrics.error) return <div className="pt-6"><ErrorText>{metrics.error.message}</ErrorText></div>

  const run = coverage?.run
  const newer = coverage?.newer
  return (
    <section aria-labelledby="results-title" className="max-w-5xl">
      <ResultsHead
        title="Test coverage"
        intro="How much of this pipeline's code is tested. Measured on each merge to main."
        button={controls.button}
        note="Runs on GitHub Actions, and uses no BigQuery."
      />
      {controls.panel}
      {metrics.data.problem && <Notice title="Test coverage can't be shown">{metrics.data.problem}</Notice>}
      {coverage && !run && !newer && (
        <Notice title="Not measured yet">The first results are saved once this pipeline has code on main.</Notice>
      )}
      {run && (
        <>
          <ResultTable run={run} />
          <p className="mt-3 text-detail text-quiet">
            Measured on {dateTime(run.started_at)}. {run.actions_url && <GitHubRunLink url={run.actions_url} />}
          </p>
        </>
      )}
      {newer && (
        <WarnText>
          The last run, on {dateTime(newer.started_at)}, failed before it measured anything.{" "}
          {newer.actions_url && <GitHubRunLink url={newer.actions_url} />}
        </WarnText>
      )}
    </section>
  )
}

/** One row per result: its name and what it means, then the result in large figures. */
function ResultTable({ run }: { run: CoverageRun }) {
  const tests = run.tests_passed + run.tests_failed
  const models = (count: number | null) => (run.models_total === null ? null : `${count} of ${run.models_total}`)
  const rows: { label: string; about: string; value: string | null; none: string; detail?: ReactNode }[] = [
    {
      label: "Python coverage",
      about: "Lines of ingest and export code that the tests run",
      value: run.lines_total ? `${Math.round((100 * run.lines_covered) / run.lines_total)}%` : null,
      none: "No Python code",
      detail: <span className="text-quiet">{run.lines_covered.toLocaleString()} of {run.lines_total.toLocaleString()} lines</span>,
    },
    {
      label: "Tests passed",
      about: "Python tests",
      value: tests ? `${run.tests_passed} of ${tests}` : null,
      none: "No tests",
      detail: run.tests_failed
        ? <Status status="fail">{run.tests_failed} failed</Status>
        : <Status status="pass">All passed</Status>,
    },
    {
      label: "Models tested",
      about: "dbt models and snapshots with at least one test",
      value: models(run.models_tested),
      none: "No transform",
    },
    {
      label: "Keys tested",
      about: "dbt models and snapshots with a key tested as unique and not null",
      value: models(run.keys_tested),
      none: "No transform",
    },
  ]
  return (
    <table aria-labelledby="results-title" className="w-full max-w-2xl border-collapse text-left text-detail tabular-nums">
      <tbody>
        {rows.map(({ label, about, value, none, detail }) => (
          <tr key={label} className="align-top">
            <th scope="row" className="border-b border-rule py-3 pr-4 font-normal sm:pr-6">
              <span className="block font-medium">{label}</span>
              <span className="block text-quiet">{about}</span>
            </th>
            <td className="border-b border-rule py-3 text-right whitespace-nowrap">
              {value === null ? <span className="text-quiet">{none}</span> : (
                <>
                  <span className="block text-xl/6 font-medium">{value}</span>
                  {detail && <span className="mt-0.5 block">{detail}</span>}
                </>
              )}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}
