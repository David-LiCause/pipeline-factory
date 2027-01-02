# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

- **Primary: the maintainer.** They check each pipeline's status, README and data flow from a local copy of the app.
- **Secondary: open source developers on GitHub.** They find the repo interesting and want to look around, use it, or start their own factory from it. They need to see quickly what Pipeline Factory is, what makes it different, and that it works, often from the app and with no knowledge of the repo.

## Product Purpose

Pipeline Factory is a personal software factory for building data pipelines with dlt, dbt and BigQuery. The app shows how the factory works and what it has built.

It succeeds when the maintainer can quickly check what the factory has built, and when another developer leaves understanding how human review is kept narrow and how to start from the repo.

## Positioning

1. **Narrow human review (first priority).** People review each pipeline's README, which holds its intent, data flow and business rules, and its cost and test coverage metrics. AI builds and maintains the code and tests.
2. **Proven by real pipelines (second priority).** The app shows each pipeline as it is, including what isn't built or approved yet. Cost and test coverage results will be added.

## Operating Context

- The app runs locally with `make app`. It isn't hosted yet.
- It reads the pipelines' READMEs from the repo, and needs no login.
- The development process has four steps: a person defines the intent, AI builds the ingest step and explores the data, a person defines the business rules, and AI builds the transform and export steps. Each step ends in a pull request, which a person reviews and merges.

## Capabilities and Constraints

**Built**
- **Main page:** one scrolling page with an overview (description, human review scope and how it works), then a card for each pipeline. It is the landing page.
- **Pipeline pages:** purpose, status, schedule and a link to GitHub, then two tabs: README and Data flow.

**Planned, not built**
- Hosting, for anyone to read.
- Saving the cost and test coverage of each pipeline, and a tab for each: Cost metrics and Test coverage. Their run buttons will only work locally.
- An animated graphic of the factory on the main page.

**Constraints**
- The app never starts a prd run, changes a schedule or shows a pipeline's data.
- The stack is React, Vite, TypeScript and Tailwind with Tremor components, plus a FastAPI backend.

**Terms**
- **Pipeline:** loads data from one or more sources, models it in BigQuery and, if needed, sends it somewhere else.
- **Ingest:** the step that loads raw data into BigQuery, with dlt.
- **Transform:** the step that cleans, tests and models the data inside BigQuery, with dbt.
- **Export:** the optional step that delivers the finished tables to where they're needed, with dlt.

## Brand Commitments

- The app shows its name as Pipeline Factory; the repo is `pipeline-factory`.
- The visual direction is in `DESIGN.md`.

## Evidence on Hand

- Pipeline READMEs, including their status, open questions and data flow.
- The human and AI scope diagram: `docs/images/human-vs-ai-scope.svg`.
- The factory's process, described in the root `README.md`, and its public record of issues and pull requests on GitHub.

There are no saved cost or test coverage results yet. No testimonials, customers, adoption figures or time-saved figures have been supplied. Do not invent them.

## Product Principles

1. **Clear to a skimmer.** The main point makes sense without reading the docs.
2. **Explain the review boundary first.** Show what people review and what AI handles before going into technical detail.
3. **Prove it with what's real.** Use only actual numbers, and show unapproved pipelines and missing results honestly.
4. **Keep the detail within reach.** A reader who wants more can get from a summary to the README, data flow and code behind it.

## Accessibility & Inclusion

- Body text meets a contrast ratio of at least 4.5:1.
- Every interactive element has a visible keyboard focus state.
- Status and type are never shown by color alone.
- Motion respects the reduced motion setting.
