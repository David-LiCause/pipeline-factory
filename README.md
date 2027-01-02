# Pipeline Factory

Live site: [pipeline-factory.davidlicause.com](https://pipeline-factory.davidlicause.com)

A personal software factory for building scalable data pipelines with [dlt](https://dlthub.com/docs/intro), [dbt](https://docs.getdbt.com/docs/introduction), and [BigQuery](https://cloud.google.com/bigquery/docs/introduction).

A core challenge in moving to a software factory is deciding where human review is needed. This repo takes an opinionated approach, based on these principles:

- **Consistent architecture:** Every pipeline has the same shape: ingest, transform and, if needed, export.
- **The README is the spec:** Each pipeline's README defines its intent and business rules in plain language. AI makes the code match it.
- **Narrow scope for human review:** Humans review intent, business rules, cost per run and test coverage. AI builds and maintains the code and tests.
- **Strict conformance tests:** CI/CD checks keep every pipeline in the same structure and prevent drift.

## Pipeline Architecture: Overview

Every pipeline follows the same three steps, with BigQuery at the center:

- **Data ingest:** [dlt](https://dlthub.com/docs/intro) loads raw data into BigQuery from one or more sources, such as public APIs, file downloads and open datasets.
- **Data transform:** [dbt](https://docs.getdbt.com/docs/introduction) cleans, tests and models that data inside BigQuery, moving it through staging, intermediate and mart layers.
- **Data export (optional):** [dlt](https://dlthub.com/docs/intro) delivers the finished marts to wherever they're needed, such as Cloud Storage or Supabase.

## Pipeline Architecture: Boundary for Human Review

Every pipeline has a clear boundary for human review. The scope is kept intentionally narrow: the README, which defines the pipeline's intent and business rules, plus its cost and test coverage metrics. AI builds and maintains the code and tests to match the README.

![Human vs AI scope](docs/images/human-vs-ai-scope.svg)

## Software Factory Development Process

Two challenges make it harder to translate intent into working code for data pipelines than for most software:

- **Failures are often silent:** A pipeline can run without errors, pass its tests and still be wrong. The SQL is valid, but it rests on an assumption nobody agreed to, such as which records count as active or how duplicates are handled.
- **Requirements depend on the data:** Many of those decisions can't be specified up front, because the questions only surface once the data has been loaded and explored.

This process is designed around both. Requirements are defined in two rounds, before and after exploring the data. AI raises judgment calls as questions instead of making them silently, and each answer becomes a written business rule that the code is tested against.

It runs on Claude Skills, GitHub Issue templates and GitHub Actions. Steps 1 to 4 each end in a pull request, which the human reviews and merges as described in step 5.

### 1. Human: Define intent

Run the `define-intent` skill, which interviews the human to define what can be known up front:

1. **Product intent:** Align on what the pipeline is for, including its purpose, the business questions it should answer, the data sources it uses and which data to load from them.

### 2. AI: Build data ingestion and explore the data

1. **Build data ingestion:** Load the source data into a dev environment and open a PR.
2. **Profile the data:** Explore the data for gaps, duplicates, odd values and conflicts. Draft the rest of the README, and list each judgment call as an open question, with the evidence found and a suggested answer.

### 3. Human: Define business rules

Run the `define-business-rules` skill, which interviews the human on each open question outlined in the README:

1. **Make the judgment calls:** Decide how each open question should be handled, and record the decision as a business rule in the README.
2. **Create tickets:** Use templatized GitHub issues to scope the work for building the transform and export steps.

### 4. AI: Build the transform and export steps

1. **Build to match the README:** Write the dbt models, and the export if there is one, to match the README.
2. **Account for every business rule:** Each PR lists its rules as Met, Needs decision or Blocked. A rule only counts as Met if a test would fail when it's broken.
3. **Flag new questions:** If the data raises something the README doesn't cover, ask the human instead of guessing.

### 5. Human: Review and merge

Review each PR, focusing on the human scope defined above:

1. **Review the PR:** Review the templatized PR and check that the scope of the work aligns with the intent and business rules in the README. Then review the cost metrics and test coverage.
2. **Manual gate for protected files:** Manually approve any change to the files that define the project structure or business rules, such as standards, skills, pipeline READMEs and CI/CD checks.
3. **Merge the PR:** Merge the changes after the scoped review.
