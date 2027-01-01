# pipeline-factory

Builds data pipelines with dlt, dbt and BigQuery. The owner approves what each pipeline is for and its business rules, in
its README. AI writes the code to match.

## Layout

```
pipelines/<pipeline>/   README.md, ingest/ (dlt), transform/ (dbt), export/ (dlt), tests/
shared/                 code every pipeline uses
  ingest/ export/       the load and export runners
  transform/            the shared dbt package
  clients/              BigQuery, Cloud Storage and Supabase
  *.py                  the command line, settings, data checks, dbt runner, metrics, compare and test fixtures
  tests/                tests of the shared code
apps/                   the web app. Only a placeholder for now
standards/              how to build a pipeline: docs, templates and conformance tests
notebooks/<pipeline>/   marimo notebooks for exploring data
infrastructure/         Terraform. Only the owner changes it
.agents/skills/         skills, each linked from .claude/skills/
```

`cms_medicare_ncd` is the example to follow, and for exports `hugging_face` (a file) or `clinicaltrials_gov` (Supabase).

## Commands

```sh
uv sync                                                # once
make unit-tests                                        # every check a pull request must pass
make run-pipeline name=<pipeline>                      # ingest, transform and export, in dev
make run-ingest name=<pipeline> limit=3                # a small load into a local file, with no Google Cloud access
make integration-tests name=<pipeline> twice=1         # run it in dev twice, to check for duplicates
make metrics name=<pipeline>                           # cost and test coverage, for the pull request
make compare name=<pipeline> since=<time>              # what a change did to its dev tables
uv run python standards/templates/new_pipeline.py <name> --add <readme|ingest|transform|export|schedule>
```

Use `uv` for everything Python: `uv run` to run it, and `uv add` or `uv remove` for packages.

## Before you start

Use the skill for the step you're on. [`process.md`](standards/docs/process.md) lists them in order. To build whatever is ready,
use `build-next-issue` for one ticket, or `build-next-project` for one pipeline. Otherwise, read the pipeline's README, then
the standard for what you're changing:

| Changing | Read |
| --- | --- |
| A README, or which files a pipeline has | [`pipeline.md`](standards/docs/pipeline.md) |
| `ingest/` | [`ingest.md`](standards/docs/ingest.md) |
| `transform/` | [`transform.md`](standards/docs/transform.md) |
| `export/` | [`export.md`](standards/docs/export.md) |
| Names of anything | [`names.md`](standards/docs/names.md) |
| Something the README doesn't cover | [`defaults.md`](standards/docs/defaults.md) |
| Tests, dev runs or metrics | [`testing.md`](standards/docs/testing.md) |
| Pull requests, tickets or protected files | [`process.md`](standards/docs/process.md) |

## Rules

- **Never write to prd,** or start a workflow that does. Only GitHub Actions on `main` writes to it, and only the owner
  starts a run.
- **Don't change anything in `infrastructure/`,** run `terraform`, or change Google Cloud another way. Pipeline runs
  create their own dev dataset, and that's all.
- **Don't change a business rule in a build pull request.** Mark it Needs decision, and let the owner answer.
- **Never present a guess as the owner's decision.** Put it under Open questions in the README.
- **Never commit secrets,** `.env`, `*.tfvars`, Terraform state or data. Keep project IDs, bucket names and email
  addresses out of code, docs and logs.
- **Never loosen a test or a limit to get a pass.** If a limit or a permission stops you, say so and stop.
- **Never merge or approve a pull request yourself.**
- **Keep instructions in `AGENTS.md`.** Don't add a `CLAUDE.md`, because Claude Code would then stop reading this file.
