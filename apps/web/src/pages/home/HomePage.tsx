// The main page, at /: the overview, then the pipelines. Each part is an
// anchor (/#pipelines), which the sidebar links to. One pipeline's page has its own route.

import type { CSSProperties } from "react"

import { usePipelines } from "@/api/pipelines"
import { inlineMarkdown } from "@/components/Markdown"
import { PipelineIndex } from "@/pages/pipelines/PipelinesPage"

import { FactoryGraphic } from "./FactoryGraphic"
import { anchor } from "./IndexSection"
import { ReviewScope } from "./ReviewScope"
import { useAnchorScroll } from "./useAnchorScroll"

export default function HomePage() {
  // The list loads after the page opens and makes it longer, so the scroll waits for it.
  useAnchorScroll(!usePipelines().isPending)
  return (
    <>
      <Overview />
      <PipelineIndex />
    </>
  )
}

// A short version of the process in the root README: keep the two consistent.
const steps = [
  {
    title: "1. Human: define intent",
    text: "Run the `define-intent` skill, which interviews you about what can be known before seeing the data.",
    parts: ["What the pipeline is for", "The business questions it should answer", "The data sources, and which data to load from them"],
  },
  {
    title: "2. AI: build ingest and explore the data",
    text: "AI loads the source data into a dev environment and profiles it.",
    parts: [
      "Look for gaps, duplicates, odd values and conflicts",
      "Draft the rest of the README",
      "List each judgment call as an open question, with evidence and a suggested answer",
    ],
  },
  {
    title: "3. Human: define business rules",
    text: "Run the `define-business-rules` skill, which interviews you on each open question.",
    parts: [
      "Decide how to handle each question",
      "Record each decision as a business rule in the README",
      "Create tickets for the transform and export steps",
    ],
  },
  {
    title: "4. AI: build transform and export",
    text: "AI writes the dbt models, and the export if there is one, to match the README.",
    parts: [
      "Account for every business rule in the pull request",
      "Count a rule as met only if a test would fail when it's broken",
      "Ask about anything the README doesn't cover, instead of guessing",
    ],
  },
]

function Overview() {
  return (
    <section id="overview" tabIndex={-1} aria-labelledby="page-title" className={anchor}>
      <h1 id="page-title" className="text-headline font-medium sm:text-hero">
        Pipeline Factory
      </h1>
      <p className="mt-4 max-w-[65ch] text-name text-quiet">
        A personal software factory for building data pipelines with dlt, dbt and BigQuery. Every
        pipeline has the same steps: ingest, transform and, if needed, export.
      </p>

      {/* The graphics and steps share one left edge, indented from the headings. The drawing has a little
          blank space at its left, 1% of its width, so its box starts that much further out. */}
      <div className="lg:ml-[calc(2.5rem-0.7%)] lg:w-[70%] lg:min-w-[36rem]">
        <FactoryGraphic />
      </div>

      <h2 className="mt-16 text-section font-medium">Human review scope</h2>
      <p className="mt-1 max-w-[65ch] text-detail text-quiet">
        Each pipeline's README defines its intent and business rules in plain language. People review
        the README and the cost and test coverage metrics. AI builds and maintains the code and tests
        to match.
      </p>
      <ReviewScope />

      <h2 className="mt-16 text-section font-medium">How it works</h2>
      <p className="mt-1 max-w-[65ch] text-detail text-quiet">
        Many questions about a pipeline only come up once its data is loaded. So people define the
        requirements in two rounds, before and after AI explores the data. Each step ends in a pull
        request, which a person reviews and merges.
      </p>
      {/* A line down the left fills as the reader scrolls, and each step arrives as it gets there. */}
      <div className="relative mt-8 max-w-[35rem] sm:ml-8 lg:ml-10">
        <div aria-hidden className="absolute top-2 bottom-0 left-1 w-px bg-rule">
          <div className="scroll-line size-full bg-ink" />
        </div>
        <ol className="space-y-12">
          {steps.map((step) => (
            <li key={step.title} className="scroll-step relative pl-8">
              <span aria-hidden className="absolute top-2 left-0 size-[9px] rounded-full border border-rule-strong bg-ground" />
              <span aria-hidden className="scroll-dot absolute top-2 left-0 size-[9px] rounded-full bg-ink" />
              <div className="scroll-step-part">
                <h3 className="text-name font-medium">{step.title}</h3>
                <p className="mt-1 max-w-[65ch] text-detail text-quiet">{inlineMarkdown(step.text)}</p>
              </div>
              <ul className="mt-3 space-y-1.5 text-detail">
                {step.parts.map((part, i) => (
                  <li key={part} className="scroll-step-item flex gap-2.5" style={{ "--i": i + 1 } as CSSProperties}>
                    <span aria-hidden className="mt-[7px] size-1.5 shrink-0 rounded-full bg-ink" />
                    {part}
                  </li>
                ))}
              </ul>
            </li>
          ))}
        </ol>
      </div>
    </section>
  )
}
