// The tabs of a pipeline's page: README (the default), Graph, Cost metrics, Integration tests, Data
// tests and Unit tests. The tab is in the URL (?tab=graph), so links to it can be shared. A link to
// a tab that isn't shown opens the README.

import { useSearchParams } from "react-router"

import type { PipelineDetail } from "@/api/pipelines"
import { CostView } from "@/components/CostView"
import { CoverageView } from "@/components/CoverageView"
import { DataFlowView } from "@/components/DataFlowView"
import { IntegrationView } from "@/components/IntegrationView"
import { Markdown } from "@/components/Markdown"
import { Callout, Quiet, Tabs } from "@/components/ui"
import { splitReadme } from "@/lib/readme"

const RENAMED: Record<string, string> = { "data-flow": "graph", coverage: "unit-tests" } // so that old links still work

export function PipelineTabs({ pipeline, path }: { pipeline: PipelineDetail; path: string }) {
  const [searchParams] = useSearchParams()
  const tabs = [
    { key: "readme", label: "README", shown: true },
    { key: "graph", label: "Graph", shown: pipeline.graph.nodes.length > 0 },
    { key: "cost", label: "Cost metrics", shown: true },
    { key: "integration-tests", label: "Integration tests", shown: true },
    { key: "data-tests", label: "Data tests", shown: true },
    { key: "unit-tests", label: "Unit tests", shown: true },
  ] as const
  const shown = tabs.filter((t) => t.shown)
  const asked = searchParams.get("tab") ?? ""
  const tab = shown.find((t) => t.key === (RENAMED[asked] ?? asked))?.key ?? "readme"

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
      {tab === "graph" && <DataFlowView graph={pipeline.graph} />}
      {/* The keys give each pipeline its own run button. */}
      {tab === "cost" && <CostView key={pipeline.name} name={pipeline.name} />}
      {tab === "unit-tests" && <CoverageView key={`${pipeline.name} unit`} name={pipeline.name} show="unit" />}
      {tab === "data-tests" && <CoverageView key={`${pipeline.name} data`} name={pipeline.name} show="data" />}
      {tab === "integration-tests" && <IntegrationView key={pipeline.name} name={pipeline.name} />}
    </>
  )
}

function ReadmeView({ pipeline }: { pipeline: PipelineDetail }) {
  const { note, body } = splitReadme(pipeline.readme)
  const file = `pipelines/${pipeline.name}/README.md`
  return (
    <div className="pt-6">
      {note && (
        <div className="mb-8 max-w-[75ch]">
          <Callout title={note.title}>
            <Markdown file={file}>{note.text}</Markdown>
          </Callout>
        </div>
      )}
      {body ? <Markdown file={file}>{body}</Markdown> : <Quiet>The README is empty.</Quiet>}
    </div>
  )
}
