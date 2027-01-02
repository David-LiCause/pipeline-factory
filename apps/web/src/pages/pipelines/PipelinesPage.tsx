// Pipelines: PipelineIndex is the main page's grid of cards, one per pipeline. /pipelines/<name> is
// that pipeline's page: its purpose, status and schedule, then its tabs (see PipelineTabs).

import type { ReactNode } from "react"
import { Link, useParams } from "react-router"

import { isNotFound, usePipeline, usePipelines, type PipelineDetail, type PipelineSummary } from "@/api/pipelines"
import { GitHubLink } from "@/components/GitHubLink"
import { PipelineTabs } from "@/components/PipelineTabs"
import { Breadcrumbs, Card, CardGrid, ErrorText, PageHead, Quiet, Status, Tag } from "@/components/ui"
import { capitalized } from "@/lib/format"
import { IndexSection } from "@/pages/home/IndexSection"

export function PipelineIndex() {
  const pipelines = usePipelines()
  const count = pipelines.data?.length
  return (
    <IndexSection
      id="pipelines"
      title="Pipelines"
      last
      count={count === undefined ? undefined : `${count} pipeline${count === 1 ? "" : "s"}`}
      description="Open one to read its README, and see its data flow, cost and test coverage."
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
              foot={
                <>
                  {p.steps_built.length > 0 && (
                    <span className="flex flex-wrap gap-1.5">
                      <span className="sr-only">Steps built:</span>
                      {p.steps_built.map((step) => (
                        <Tag key={step} kind={step} />
                      ))}
                    </span>
                  )}
                  <PipelineStatus pipeline={p} />
                </>
              }
            />
          ))}
        </CardGrid>
      )}
    </IndexSection>
  )
}

/** "Building" or "Built", and whether the owner still has to approve the README. */
function PipelineStatus({ pipeline }: { pipeline: PipelineSummary }) {
  return (
    <span className="flex flex-wrap items-center gap-x-3 gap-y-1">
      <span>{capitalized(pipeline.status)}</span>
      {!pipeline.approved && <Status status="attention">Not approved yet</Status>}
    </span>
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
      <dl className="mt-4 grid max-w-[65ch] grid-cols-[auto_1fr] gap-x-6 gap-y-1.5 text-detail">
        <Fact label="Status">
          <PipelineStatus pipeline={pipeline} />
        </Fact>
        {pipeline.schedule && <Fact label="Schedule">{capitalized(pipeline.schedule)}</Fact>}
      </dl>
      <GitHubLink path={`pipelines/${pipeline.name}`} />
      <PipelineTabs pipeline={pipeline} path={`/pipelines/${pipeline.name}`} />
    </>
  )
}

function Fact({ label, children }: { label: string; children: ReactNode }) {
  return (
    <>
      <dt className="text-quiet">{label}</dt>
      <dd>{children}</dd>
    </>
  )
}
