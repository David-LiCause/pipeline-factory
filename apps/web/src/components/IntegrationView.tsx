// The Integration tests tab: whether the last run of the whole pipeline in dev passed. It's the same run
// that the Cost metrics tab measures.

import { useMetrics, type IntegrationRun } from "@/api/metrics"
import { ResultTable } from "@/components/ResultTable"
import { useRunControls, WHOLE_RUN } from "@/components/RunControls"
import { ErrorText, GitHubRunLink, Notice, Quiet, ResultsHead, Status, WarnText } from "@/components/ui"
import { dateTime } from "@/lib/format"

const results = {
  passed: <Status status="pass">Passed</Status>,
  failed: <Status status="fail">Failed</Status>,
  incomplete: <span className="text-quiet">Incomplete</span>,
}

export function IntegrationView({ name }: { name: string }) {
  const metrics = useMetrics(name)
  const controls = useRunControls({
    name,
    ...WHOLE_RUN,
    canRun: !metrics.data?.problem && !!metrics.data?.can_run.includes("cost"),
    loading: metrics.isFetching,
    lastSavedAt: metrics.data?.cost?.last_saved_at,
  })
  if (metrics.isPending) return <div className="pt-6"><Quiet>Loading the results…</Quiet></div>
  if (metrics.error) return <div className="pt-6"><ErrorText>{metrics.error.message}</ErrorText></div>

  const { integration, problem } = metrics.data
  const run = integration?.run
  const newer = integration?.newer
  return (
    <section aria-labelledby="results-title" className="max-w-5xl">
      <ResultsHead
        title="Integration tests"
        intro="One real run of the whole pipeline in dev, with real data. It passes if every step does."
        button={controls.button}
        note="The same run as on Cost metrics. Always uses dev."
      />
      {controls.panel}
      {problem && <Notice title="The results can't be shown">{problem}</Notice>}
      {integration && !run && (
        <Notice title="Not measured yet">The result is saved when the whole pipeline runs in dev on GitHub Actions.</Notice>
      )}
      {run && (
        <>
          <ResultTable
            rows={[
              {
                label: "End-to-end pipeline run",
                about: "Every step, in order, in dev",
                value: results[run.status],
                detail: run.status !== "passed" && <span className="whitespace-normal text-quiet">{problems(run)}</span>,
              },
            ]}
          />
          <p className="mt-3 text-detail text-quiet">
            Ran on {dateTime(run.started_at)}. {run.actions_url && <GitHubRunLink url={run.actions_url} />}
          </p>
        </>
      )}
      {newer && (
        <WarnText>
          A newer run, on {dateTime(newer.started_at)}, isn't shown because {problems(newer)}.{" "}
          {newer.actions_url && <GitHubRunLink url={newer.actions_url} />}
        </WarnText>
      )}
    </section>
  )
}

/** What went wrong, such as "ingest failed and transform has no saved result". */
function problems({ failed, missing }: IntegrationRun): string {
  return new Intl.ListFormat("en-US").format([
    ...failed.map((step) => `${step} failed`),
    ...missing.map((step) => `${step} has no saved result`),
  ])
}
