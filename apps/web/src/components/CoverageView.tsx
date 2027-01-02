// The Unit tests and Data tests tabs, from the last results saved on main. One run measures both. The
// results stay up while a run is going.

import { useMetrics, type CoverageRun } from "@/api/metrics"
import { ResultTable, type Result } from "@/components/ResultTable"
import { useRunControls } from "@/components/RunControls"
import { ErrorText, GitHubRunLink, Notice, Quiet, ResultsHead, Status, WarnText } from "@/components/ui"
import { dateTime } from "@/lib/format"

const RUN_NOTE = "Runs on GitHub Actions, and uses no BigQuery."

const tabs = {
  unit: {
    title: "Unit tests",
    intro: "Tests of the Python code that loads and exports the data. They use made-up data. Measured on each merge to main.",
    button: "Run tests",
    note: `Also updates Data tests. ${RUN_NOTE}`,
    rows: unitRows,
  },
  // Only which models have tests is saved, not whether the tests passed, so nothing here may say so.
  data: {
    title: "Data tests",
    intro:
      "How many dbt models have tests: data tests on the real tables, or unit tests of the SQL. These are counts, not results. The tests run with the transform step. Counted on each merge to main.",
    button: "Count again",
    note: `Also updates Unit tests. ${RUN_NOTE}`,
    rows: dataRows,
  },
}

export function CoverageView({ name, show }: { name: string; show: keyof typeof tabs }) {
  const tab = tabs[show]
  const metrics = useMetrics(name)
  const coverage = metrics.data?.coverage
  const controls = useRunControls({
    name,
    check: "coverage",
    label: tab.button,
    canRun: !metrics.data?.problem && !!metrics.data?.can_run.includes("coverage"),
    loading: metrics.isFetching,
    lastSavedAt: (coverage?.newer ?? coverage?.run)?.started_at,
  })
  if (metrics.isPending) return <div className="pt-6"><Quiet>Loading the results…</Quiet></div>
  if (metrics.error) return <div className="pt-6"><ErrorText>{metrics.error.message}</ErrorText></div>

  const run = coverage?.run
  const newer = coverage?.newer
  return (
    <section aria-labelledby="results-title" className="max-w-5xl">
      <ResultsHead
        title={tab.title}
        intro={tab.intro}
        button={controls.button}
        note={tab.note}
      />
      {controls.panel}
      {metrics.data.problem && <Notice title="The results can't be shown">{metrics.data.problem}</Notice>}
      {coverage && !run && !newer && (
        <Notice title="Not measured yet">The first results are saved once this pipeline has code on main.</Notice>
      )}
      {run && (
        <>
          <ResultTable rows={tab.rows(run)} />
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

function unitRows(run: CoverageRun): Result[] {
  const tests = run.tests_passed + run.tests_failed
  return [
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
      label: "Python coverage",
      about: "Lines of ingest and export code that the tests run",
      value: run.lines_total ? `${Math.round((100 * run.lines_covered) / run.lines_total)}%` : null,
      none: "No Python code",
      detail: <span className="text-quiet">{run.lines_covered.toLocaleString()} of {run.lines_total.toLocaleString()} lines</span>,
    },
  ]
}

function dataRows(run: CoverageRun): Result[] {
  const models = (count: number | null) => (run.models_total === null ? null : `${count} of ${run.models_total}`)
  return [
    {
      label: "Models with tests",
      about: "dbt models and snapshots with at least one data test or unit test",
      value: models(run.models_tested),
      none: "No transform",
    },
    {
      label: "Models with a tested key",
      about: "dbt models and snapshots with a key tested as unique and not null",
      value: models(run.keys_tested),
      none: "No transform",
    },
  ]
}
