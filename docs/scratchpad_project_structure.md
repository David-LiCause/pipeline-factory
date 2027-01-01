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

Ten skills, in `.agents/skills/`. They follow the development process above.

| Group | Skill | What it does |
| --- | --- | --- |
| Interviews (owner starts these) | `define-intent` | Interviews the owner on the intent and what to ingest. Opens a PR with the project folder and the first README sections, and creates the ingest and profile tickets |
| | `define-business-rules` | Goes through each open question with the notebook open. Finishes the README and creates the transform and export tickets |
| | `launch-pipeline` | Adds the schedule, walks the owner through the first prd run, then turns the schedule on |
| Build (AI, one ticket each) | `build-ingest` | Builds the load, runs it in dev and opens a PR |
| | `profile-data` | Explores the data in a notebook. Opens a PR with draft README sections and open questions |
| | `build-transform` | Writes tests, then dbt models. Opens a PR with each rule's status |
| | `build-export` | Builds the export. Opens a PR with each rule's status |
| Automate | `build-next-issue` | Picks the next ready ticket, or a PR where the owner requested changes, and runs the matching skill |
| | `build-next-project` | Runs all the ready build skills for one pipeline, in order |
| Fix | `debug-pipeline` | Finds the cause of a failed run or wrong data, then opens a ticket for the right skill |

**`build-next-project` has two parts,** with the business rules interview between them:

```
define-intent                          owner
  └─ build-next-project, part 1        build-ingest → profile-data
define-business-rules                  owner
  └─ build-next-project, part 2        build-transform → build-export
launch-pipeline                        owner
```

- **It works out which part to run** from the open tickets, and always stops at the interview.
- **It waits for the owner's PR to merge before starting a part:** the intent PR for part 1, and the business rules PR
  for part 2.
- **Within a part, it doesn't wait for a merge.** The second skill only needs the data the first one left in dev. If
  review changes the first PR, the second may need a rerun.

**One ticket per pipeline at a time,** because every branch writes to the same dev dataset. Different pipelines can run
in parallel.

**Changing an existing pipeline** uses the same skills, from a different starting point:

| Change | Start with |
| --- | --- |
| New source or new purpose | `define-intent` |
| New or changed business rule | `define-business-rules` |
| Code doesn't match the README | The build skill for that step |

**Keep skills short:** only the steps and the handoff. How to write the code goes in `standards/docs/`, the README format
in `standards/templates/`, and the rule status table in the PR template.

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
