# pipeline-factory

A personal software factory for data pipelines. Each one loads a source with dlt, cleans it with dbt in BigQuery, and can
send the result somewhere else. I decide what a pipeline is for and how it should behave. AI writes the code.

## What I review

| | Where |
| --- | --- |
| **Intent and business rules** | Each pipeline's README |
| **Cost per run** | Each pull request |
| **Test coverage** | Each pull request |

I don't read the code. Checks make sure that every pipeline has the same shape and matches its README, and changes to
shared code, standards and READMEs wait for my approval.

## Pipelines

| Pipeline | What it has | Status |
| --- | --- | --- |
| [`cms_medicare_ncd`](pipelines/cms_medicare_ncd/README.md) | What Medicare covers nationally | README waiting for my answers. Not in prd yet |
| [`hugging_face`](pipelines/hugging_face/README.md) | Popular AI models, datasets and Spaces | README waiting for my answers. Not in prd yet |
| [`clinicaltrials_gov`](pipelines/clinicaltrials_gov/README.md) | Sepsis trials | README waiting for my answers. Not in prd yet |

## How a pipeline gets built

1. **Define intent:** AI interviews me, and writes the first half of the README.
2. **Build ingest:** AI loads the source in dev.
3. **Profile:** AI explores the data, and turns anything unclear into questions.
4. **Define business rules:** I answer the questions, which finishes the README.
5. **Build transform, then export:** AI makes the code match the README, and reports on each rule.
6. **Launch:** I start the first prd run, then turn on the schedule.

Two skills do the building in steps 2, 3 and 5. `/build-next-project` takes one pipeline as far as it can go without me, and
`/build-next-issue` builds the next ready ticket. I ask for changes by leaving a comment on the pull request.

The full process is in [`standards/docs/process.md`](standards/docs/process.md), and the rest of the rules are in
[`standards/`](standards/AGENTS.md). [`AGENTS.md`](AGENTS.md#layout) shows what each folder is for. A web app will go in
[`apps/`](apps/README.md), which is only a placeholder for now.

## Setup

1. Install [uv](https://docs.astral.sh/uv/), then run `uv sync`.
2. Copy `.env.example` to `.env` and fill it in.
3. Run `gcloud auth application-default login`. Your Google account needs permission to act as the agent service account.
4. Try it: `make run-pipeline name=cms_medicare_ncd` runs a whole pipeline in dev.

**In a Claude Code cloud session,** skip steps 2 and 3. Set `GCP_PROJECT_ID` and `GCP_BUCKET` as environment variables, and
add the service account key as a **network secret** for `bigquery.googleapis.com` and `storage.googleapis.com`. A proxy
adds the login to each request, so the code only holds a placeholder. Supabase exports can't run there, so
[GitHub runs them](standards/docs/export.md#supabase-from-a-cloud-session).

**Supabase** is only needed for exports to it. [`export.md`](standards/docs/export.md#setting-up-supabase) has the setup.

## Everyday commands

```sh
make run-pipeline name=cms_medicare_ncd     # run a pipeline in dev
make unit-tests                             # every check a pull request must pass
make metrics name=cms_medicare_ncd          # what the last dev run cost, and test coverage
```

[`testing.md`](standards/docs/testing.md) has the rest. To explore data, run `/bigquery-notebook` in Claude Code.
