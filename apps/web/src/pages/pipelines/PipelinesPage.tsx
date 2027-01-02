// Pipelines: PipelineIndex is the main page's grid of cards, one per pipeline. /pipelines/<name> is
// that pipeline's page: its purpose and whether it is still being built, then its tabs (see PipelineTabs).

import { Link, useParams } from "react-router"

import { isNotFound, usePipeline, usePipelines, type PipelineDetail } from "@/api/pipelines"
import { GitHubLink } from "@/components/GitHubLink"
import { PipelineTabs } from "@/components/PipelineTabs"
import { Breadcrumbs, Card, CardGrid, ErrorText, PageHead, Quiet } from "@/components/ui"
import { capitalized } from "@/lib/format"
import { IndexSection } from "@/pages/home/IndexSection"

/** The only status shown: a finished pipeline has none. */
const IN_PROGRESS = "Work in progress"

export function PipelineIndex() {
  const pipelines = usePipelines()
  const count = pipelines.data?.length
  return (
    <IndexSection
      id="pipelines"
      title="Pipelines"
      last
      count={count === undefined ? undefined : `${count} pipeline${count === 1 ? "" : "s"}`}
      description="Data pipelines built with dlt, dbt and BigQuery. Click into one to see its README, graph, cost metrics and tests."
    >
      {pipelines.isPending && <Quiet>Loading pipelines…</Quiet>}
      {pipelines.error && <ErrorText>{pipelines.error.message}</ErrorText>}
      {pipelines.data && (
        <CardGrid label="Pipelines">
          {pipelines.data.map((p) => (
            <Card
              key={p.name}
              to={`/pipelines/${p.name}`}
              name={p.name}
              description={capitalized(p.purpose)}
              foot={p.in_progress && IN_PROGRESS}
            />
          ))}
        </CardGrid>
      )}
    </IndexSection>
  )
}

export default function PipelinesPage() {
  const { name = "" } = useParams()
  const pipeline = usePipeline(name)
  return (
    <>
      <Breadcrumbs trail={[{ label: "Pipelines", to: "/pipelines" }, { label: name }]} />
      {pipeline.isPending && <Quiet>Loading the pipeline…</Quiet>}
      {isNotFound(pipeline.error) ? (
        <NotFound name={name} />
      ) : (
        pipeline.error && <ErrorText>{pipeline.error.message}</ErrorText>
      )}
      {pipeline.data && <PipelineView pipeline={pipeline.data} />}
    </>
  )
}

function NotFound({ name }: { name: string }) {
  return (
    <>
      <PageHead title="Pipeline not found" />
      <p className="mt-4 max-w-[65ch] text-detail text-quiet [overflow-wrap:anywhere]">
        There's no pipeline called "{name}".{" "}
        <Link to="/pipelines" className="text-ink underline decoration-rule-strong hover:decoration-ink">
          See all pipelines
        </Link>
      </p>
    </>
  )
}

function PipelineView({ pipeline }: { pipeline: PipelineDetail }) {
  return (
    <>
      <PageHead title={pipeline.name} />
      <p className="mt-4 max-w-[65ch] text-detail text-quiet">{capitalized(pipeline.purpose)}</p>
      {pipeline.in_progress && (
        <dl className="mt-4 flex gap-x-6 text-detail">
          <dt className="text-quiet">Status</dt>
          <dd>{IN_PROGRESS}</dd>
        </dl>
      )}
      <GitHubLink path={`pipelines/${pipeline.name}`} />
      <PipelineTabs pipeline={pipeline} path={`/pipelines/${pipeline.name}`} />
    </>
  )
}
