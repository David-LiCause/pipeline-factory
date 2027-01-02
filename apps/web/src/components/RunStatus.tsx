// How a run on GitHub Actions is going: running, refused, or finished without saving results.

import { RiLoader4Line } from "@remixicon/react"

import type { GitHubRun } from "@/api/metrics"
import { ErrorText, GitHubRunLink, WarnText } from "@/components/ui"

export function RunStatus({
  run,
  running,
  starting,
  error,
  loading,
  lastSavedAt,
}: {
  run?: GitHubRun | null
  running: boolean
  starting: boolean
  error: Error | null
  loading: boolean // the results are being reloaded
  lastSavedAt?: string | null // when the newest saved result started
}) {
  const busy = starting || running
  // A run saves its results before it completes, so a completed run newer than them saved none.
  const savedNothing =
    run?.status === "completed" && !loading && (!lastSavedAt || new Date(run.started_at) > new Date(lastSavedAt))
  return (
    <>
      <div role="status">
        {busy && (
          <p className="flex items-center gap-2 pb-3 text-detail text-quiet">
            <RiLoader4Line className="size-4 shrink-0 animate-spin text-ink" aria-hidden />
            <span>
              {running ? "Running on GitHub Actions. This page updates when it finishes." : "Starting on GitHub Actions…"}{" "}
              {running && run && <GitHubRunLink url={run.url} />}
            </span>
          </p>
        )}
      </div>
      {!busy && error && <ErrorText>{error.message}</ErrorText>}
      {!busy && run && savedNothing && (
        <WarnText>The last run finished without saving results. <GitHubRunLink url={run.url} /></WarnText>
      )}
    </>
  )
}
