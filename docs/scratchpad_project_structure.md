# Project structure notes

Most of this has moved to [`standards/`](../standards/AGENTS.md), so each rule is written down once:

| Section | Now in |
| --- | --- |
| Terms, repo structure, human and AI scope, pipeline README | [`pipeline.md`](../standards/docs/pipeline.md) |
| Pipeline names, Cloud Storage and BigQuery structure, no Terraform change per pipeline | [`names.md`](../standards/docs/names.md) |
| Defaults | [`defaults.md`](../standards/docs/defaults.md) |
| Shared ingest and export code | [`ingest.md`](../standards/docs/ingest.md), [`export.md`](../standards/docs/export.md) |
| dbt project structure | [`transform.md`](../standards/docs/transform.md) |
| Testing, conformance tests, Makefile, GitHub Actions | [`testing.md`](../standards/docs/testing.md) |
| Development process, build PRs, protected paths | [`process.md`](../standards/docs/process.md) |

What's left is here because it isn't built yet.

## Web app (on the shelf)

It would go in `apps/`, similar to Workflow Factory's: `api/` for the backend and `web/` for the frontend.

## Skills

Eight are built, and [`process.md`](../standards/docs/process.md) lists them. Two are left, for automation:

| Skill | What it does |
| --- | --- |
| `build-next-issue` | Picks the next ready ticket, or a PR where the owner requested changes, and runs the matching skill |
| `build-next-project` | Runs all the ready build skills for one pipeline, in order |

**`build-next-project` has two parts,** with the business rules interview between them:

- **Part 1,** once the intent PR is merged: `build-ingest`, then `profile-data`.
- **Part 2,** once the business rules PR and all ingest PRs are merged: `build-transform`, then `build-export`.
- **It works out which part to run** from the open tickets, and always stops at the interview.
- **Within a part, it doesn't wait for a merge.** The second skill only needs the data the first one left in dev. If
  review changes the first PR, the second may need a rerun.

## Python models in dbt (later)

Don't set this up until a pipeline needs it. When one does, create a `docs/` folder with a guide to adding
Python models, in two steps:

1. **BigQuery DataFrames** (`submission_method="bigframes"`): define the setup, conventions and a template.
   Needs one Terraform change for APIs and roles, and a check that a spend cap covers the cost.
2. **Dataproc** (Spark), only if a model outgrows step 1. Start from the examples in the `hcpc` repo:
   - **Dataproc models that install their own packages:** each model runs `pip install` when it starts, such as
     `stg_ingest_nppes_npi_registry.py` in `src/data_pipelines/dbt_data_pipeline/models/staging/`. Since deleted,
     but still in the git history at `914972b5^`. The dbt connection settings for Dataproc aren't in the repo.
   - **Packages built ahead of time for serverless Spark:**
     `src/data_pipelines/dbt_athena/util/athena_pyspark_env_packaging/`. This is for AWS Athena, not Dataproc,
     so only the approach carries over.

Before step 2, check the current dbt and Google docs for an easier way, because the examples are over a year old.

**When to use Python:** SQL by default. Use a dbt Python model for work on data already in BigQuery that SQL
handles badly, such as machine learning. Calls to outside services, such as LLMs, go in a plain Python step,
and web scraping goes in ingestion.
