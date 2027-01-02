// The run button of a results tab. It can ask first, then follows the run on GitHub Actions. The tab
// places the two parts: `button`, and `panel` (the question, then how the run is going).

import { RiPlayFill } from "@remixicon/react"
import { useState, type ReactNode } from "react"

import { useGitHubRun, type Check } from "@/api/metrics"
import { RunStatus } from "@/components/RunStatus"
import { Button } from "@/components/ui"

/** The run that both the Cost metrics and Integration tests tabs start. */
export const WHOLE_RUN = {
  check: "cost",
  label: "Run in dev",
  confirm:
    "This runs the whole pipeline in dev, on GitHub Actions. It can cost money, and all queries share a limit of about 30 GiB a day.",
} as const

const LARGE = "min-h-11 px-5 text-name"

export function useRunControls({
  name,
  check,
  label,
  confirm,
  canRun,
  loading,
  lastSavedAt,
}: {
  name: string // the pipeline
  check: Check // what the run measures
  label: string // e.g. "Run in dev"
  confirm?: ReactNode // what the reader is asked first, if anything
  canRun: boolean
  loading: boolean // the results are being reloaded
  lastSavedAt?: string | null // when the newest saved result started
}): { button: ReactNode; panel: ReactNode } {
  const github = useGitHubRun(name, check, canRun)
  const [asking, setAsking] = useState(false)
  const [cancelled, setCancelled] = useState(false)
  if (!canRun) return { button: null, panel: null }
  const busy = github.starting || github.running

  return {
    button: !asking && (
      // After Cancel, focus comes back here.
      <Button className={LARGE} disabled={busy} autoFocus={cancelled} onClick={() => (confirm ? setAsking(true) : github.start())}>
        {!busy && <RiPlayFill className="mr-2 -ml-1 size-4 shrink-0" aria-hidden />}
        {busy ? "Running…" : label}
      </Button>
    ),
    panel: (
      <>
        {asking && (
          <div role="group" aria-label="Confirm the run" className="mb-4 flex flex-wrap items-center gap-3 rounded-card border border-rule bg-surface p-4">
            <p className="mr-auto max-w-[60ch] text-detail">{confirm}</p>
            <Button variant="secondary" className="min-h-11" onClick={() => { setAsking(false); setCancelled(true) }}>Cancel</Button>
            <Button autoFocus className={LARGE} onClick={() => { setAsking(false); setCancelled(false); github.start() }}>{label}</Button>
          </div>
        )}
        <RunStatus {...github} loading={loading} lastSavedAt={lastSavedAt} />
      </>
    ),
  }
}
