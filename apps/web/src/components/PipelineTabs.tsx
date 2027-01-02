// The tabs of a pipeline's page: README (the default), Data flow, Cost metrics and Test coverage. The tab
// is in the URL (?tab=data-flow), so links to it can be shared. A link to a tab that isn't shown opens
// the README.

import { useSearchParams } from "react-router"

import type { PipelineDetail } from "@/api/pipelines"
import { CostView } from "@/components/CostView"
import { CoverageView } from "@/components/CoverageView"
import { DataFlowView } from "@/components/DataFlowView"
import { Markdown } from "@/components/Markdown"
import { Callout, Quiet, Tabs } from "@/components/ui"
import { splitReadme } from "@/lib/readme"

export function PipelineTabs({ pipeline, path }: { pipeline: PipelineDetail; path: string }) {
  const [searchParams] = useSearchParams()
  const tabs = [
    { key: "readme", label: "README", shown: true },
    { key: "data-flow", label: "Data flow", shown: pipeline.graph.nodes.length > 0 },
    { key: "cost", label: "Cost metrics", shown: true },
    { key: "coverage", label: "Test coverage", shown: true },
  ] as const
  const shown = tabs.filter((t) => t.shown)
  const tab = shown.find((t) => t.key === searchParams.get("tab"))?.key ?? "readme"

  return (
    <>
      <Tabs
        className="mt-8"
        label={`${pipeline.name} pages`}
        tabs={shown.map(({ key, label }) => ({
          key,
          label,
          to: key === "readme" ? path : `${path}?tab=${key}`,
          current: tab === key,
        }))}
      />
      {tab === "readme" && <ReadmeView pipeline={pipeline} />}
      {tab === "data-flow" && <DataFlowView graph={pipeline.graph} />}
      {/* The keys give each pipeline its own run button. */}
      {tab === "cost" && <CostView key={pipeline.name} name={pipeline.name} />}
      {tab === "coverage" && <CoverageView key={pipeline.name} name={pipeline.name} />}
    </>
  )
}

function ReadmeView({ pipeline }: { pipeline: PipelineDetail }) {
  const { note, body } = splitReadme(pipeline.readme)
  const file = `pipelines/${pipeline.name}/README.md`
  return (
    <div className="pt-6">
      {(note || !pipeline.approved) && (
        <div className="mb-8 max-w-[75ch]">
          {note ? (
            <Callout title={note.title}>
              <Markdown file={file}>{note.text}</Markdown>
            </Callout>
          ) : (
            // Without the note, only open questions mean that it isn't approved.
            <Callout title="Not approved yet">The owner still has to answer the open questions at the end.</Callout>
          )}
        </div>
      )}
      {body ? <Markdown file={file}>{body}</Markdown> : <Quiet>The README is empty.</Quiet>}
    </div>
  )
}
