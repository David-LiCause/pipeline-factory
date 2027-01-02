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
apps/                   the web app: the frontend, its API and the metrics database
standards/              how to build a pipeline: docs, templates and conformance tests
notebooks/<pipeline>/   marimo notebooks for exploring data
infrastructure/         Terraform. Only the owner changes it
.agents/skills/         skills, each linked from .claude/skills/
```

`cms_medicare_ncd` is the example to follow, and for exports `clinicaltrials_gov` (Supabase).

## Pipelines

| Pipeline | What it has | Status |
| --- | --- | --- |
| [`cms_medicare_ncd`](pipelines/cms_medicare_ncd/README.md) | What Medicare covers nationally | Built. Not in prd yet |
| [`clinicaltrials_gov`](pipelines/clinicaltrials_gov/README.md) | Sepsis trials | Built. Not in prd yet |

## Setup

1. Install [uv](https://docs.astral.sh/uv/) and [Node.js](https://nodejs.org/) 22 or newer, then run `uv sync`. Cloud
   sessions need both too.
   Then `brew install gitleaks` and `make install-hooks`, so that every commit is [scanned for secrets](#security).
2. Copy `.env.example` to `.env` and fill it in.
3. Run `gcloud auth application-default login`. Your Google account needs permission to act as the agent service account.
4. Try it: `make run-pipeline name=cms_medicare_ncd` runs a whole pipeline in dev.

**In a Claude Code cloud session,** skip steps 2 and 3. Set `GCP_PROJECT_ID` and `GCP_BUCKET` as environment variables, and
add the service account key as a **network secret** for `bigquery.googleapis.com` and `storage.googleapis.com`. A proxy
adds the login to each request, so the code only holds a placeholder. Supabase exports can't run there, so
[GitHub runs them](standards/docs/export.md#supabase-from-a-cloud-session).

**Supabase** is only needed for exports to it. [`export.md`](standards/docs/export.md#setting-up-supabase) has the setup.

## Commands

```sh
uv sync                                                # once
make unit-tests                                        # every check a pull request must pass
make security                                          # the security part of it. Add -k to see every failure
make run-pipeline name=<pipeline>                      # ingest, transform and export, in dev
make run-ingest name=<pipeline> limit=3                # a small load into a local file, with no Google Cloud access
make integration-tests name=<pipeline> twice=1         # run it in dev twice, to check for duplicates
make metrics name=<pipeline>                           # cost and test coverage, for the pull request
make compare name=<pipeline> since=<time>              # what a change did to its dev tables
make app                                               # the web app. First time: npm --prefix apps/web ci
uv run python standards/templates/new_pipeline.py <name> --add <readme|ingest|transform|export|schedule>
```

Use `uv` for everything Python: `uv run` to run it, and `uv add` or `uv remove` for packages.

[`testing.md`](standards/docs/testing.md) has the rest. To explore data, run `/bigquery-notebook` in Claude Code.

## Security

`make security` runs ordinary scanners, with no AI: Ruff's security rules, zizmor for the GitHub workflows, gitleaks for
secrets and, when a lock file changed, an audit of the packages. It's the `Checks / Security` check on a pull request.
The repo's own rules are in `standards/conformance-tests/test_security.py`.

**The secret scan also runs before each commit,** and stops it if it finds one. `make install-hooks` turns that on for a
clone and its worktrees. Claude Code cloud sessions do it themselves when they start.

**`Collaborators only`,** another check on each pull request, fails if people other than collaborators could open pull
requests or issues, or comment. Only the owner can fix it, in GitHub's settings.

## Before you start

Use the skill for the step you're on. [`process.md`](standards/docs/process.md) lists them in order. The rest of the rules are in
[`standards/`](standards/AGENTS.md). To build whatever is ready,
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
- **If a security check fails, fix the cause.** Never add an exception, change what it looks for, or skip it with
  `--no-verify`. If you think it's a false alarm, leave it failing and tell the owner why.
- **Never merge or approve a pull request yourself.**
- **Keep instructions in `AGENTS.md`.** Don't add a `CLAUDE.md`, because Claude Code would then stop reading this file.
