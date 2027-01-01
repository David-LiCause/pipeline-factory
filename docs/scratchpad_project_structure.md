# Project structure notes

Running list. Follow similar patterns to the Workflow Factory repo.

## Terms

- **Pipeline:** the whole process for one data source. Say "pipeline", not "workflow".

## Repo structure

Grouped by pipeline, so almost every change stays in one folder:

```
pipelines/
  <pipeline>/
    README.md               what it does, where the data goes, its schedule
    ingest/                 dlt
    transform/              its dbt project
    export/                 dlt, only if it has one
    tests/                  pytest for ingest and export
shared/
  ingest/                   load runner, save raw files
  transform/                shared dbt package
  export/                   read a mart, export runner
  clients/                  BigQuery, Cloud Storage, Supabase
apps/                       web app, similar to Workflow Factory's
  api/                      backend
  web/                      frontend
standards/
  docs/  templates/  conformance-tests/
.github/workflows/
infrastructure/
Makefile
```

- **Everything in `pipelines/` is a pipeline.** Shared code sits outside it, so it's clear when a change affects
  every pipeline.
- **Schedule files stay in `.github/workflows/`,** because GitHub requires it. A conformance test checks that their
  names match the pipelines.

## Human and AI scope

Same idea as Workflow Factory, with one box per pipeline:

```
Pipeline
  Human scope
    README.md               intent and business rules
    Cost metrics            cost per run
    Test coverage metrics   line coverage for ingest and export, share of models and keys with tests for dbt
  AI scope
    Code                    ingest, transform, export and tests
```

- **The metrics are shown in each PR,** next to the business rule statuses.
- **Data checks aren't reviewed separately,** because the business rules cover them.

## Pipeline README

One per pipeline. It defines the intent and the judgment calls in plain language, and the code is built from it.
Include something only if a different answer would change the output. The examples below are made up:

```
# <pipeline>

## Intent

**Purpose:** one or two sentences.

**Sources:**
- CMS coverage database: national coverage policies, updated weekly

**Business questions:**
- Which treatments does Medicare cover, and since when?
- Which policies changed in the last 90 days?

## Data ingest

One sentence on what this step does.

**Business rules** (apply to every table):
- Reload everything each run
- Replace old versions, don't keep history

### src__policies
- **Grain:** one row per policy version
- **Upstream:** CMS policy file
- **Downstream:** mrt__policies
- **Business rules:** none beyond the above

## Data transform

One sentence on what this step does.

**Business rules** (apply to every model):
- Leave out retired policies

### mrt__policies
- **Grain:** one row per policy, latest version only
- **Upstream:** src__policies, src__benefit_categories
- **Downstream:** Supabase export
- **Business rules:**
  - "Active" means it has a start date and no end date
  - Keep policies with no benefit category, and label them "Unknown"

## Data export
(same format, one entry per export)
```

- **Intent and Data ingest** are written first. Transform and export are written after exploring the ingested data.
- **Entries are per model group** if the pipeline has groups, otherwise per model. A group's entry lists the grain of
  each `mrt__` table in it.
- **Transform only lists `mrt__` models or groups.** `stg` and `int` models belong to AI. Any judgment call in them goes
  under the `mrt__` model it affects.
- **Upstream and downstream** are approved before the code exists. After that, a conformance test compares them with
  dbt's lineage.

## Development process

The README is the spec: the owner approves it, and AI makes the code match it.

| Step | Who | What happens | Ends with |
| --- | --- | --- | --- |
| 1. Define intent | Human + AI | Interview on the intent, what to ingest and what the ingested data should look like | PR with the project folder and the README's Intent and Data ingest sections. Tickets for steps 2 and 3 |
| 2. Build ingest | AI | Builds the load and runs it in dev | PR |
| 3. Profile | AI | Explores the data in a marimo notebook. Drafts the README's transform and export sections, with anything unclear written as a question | PR with an Open questions section in the README |
| 4. Define business rules | Human + AI | Interview that goes through each question, with the notebook open | Questions replaced by business rules, in the same PR as step 3. Tickets for steps 5 and 6 |
| 5. Build transform | AI | Builds the dbt models to match the README | PR that checks the code against the README |
| 6. Build export | AI | Builds the export to match the README, if there is one | PR that checks the code against the README |

Review happens in each PR, so it isn't a separate step.

**Open questions** is a temporary README section. Each question says what was found and suggests an answer:

```
- **Should policies with no benefit category be kept?**
  - **Found:** 3% of rows have none, mostly from before 2000
  - **Suggested:** keep them, labeled "Unknown"
```

**Steps 3 and 4 share one PR,** which merges only once every question is answered. `main` never has open questions, and
building never starts from an unfinished README.

### Build PRs

Each build PR lists every business rule it covers, with a status:

| Status | Meaning |
| --- | --- |
| **Met** | Built as written, with the test that proves it |
| **Needs decision** | The data raised something the README doesn't cover |
| **Blocked** | Couldn't be built as written, and why |

**AI can't change business rules in a build PR on its own.** It flags the problem and the owner decides. Otherwise it
could rewrite the README to match its code.

**Launch** comes after the last build PR merges: add the schedule, do the first prd run, then turn the schedule on.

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

## Protected paths

**Rule:** protect a path if it defines the rules or affects every pipeline. Leave it open if it only affects one
pipeline, and let conformance tests check its shape. Protected means a pull request that changes it needs the
owner's approval to merge.

| Protected | Why |
| --- | --- |
| `standards/` | Written standards, templates and conformance tests |
| `infrastructure/` | Terraform. Stricter than the rest: agents don't change it, and only the owner applies it |
| `.github/` | CI, the approval gate and schedules |
| `.agents/`, `.claude/` | Skills and agent settings |
| `shared/` | Affects every pipeline, and includes the prd safety check |
| `pipelines/*/README.md` | The business rules the owner approves, which the code is built from |
| `README.md`, `AGENTS.md` (root) | What the project is, and the instructions agents follow |
| `Makefile`, `pyproject.toml`, `.python-version`, `.gitignore` | Commands CI runs, dependencies and tool settings |

**Open:** the rest of `pipelines/`, `apps/`, `notebooks/`, `docs/` and `uv.lock` (generated from `pyproject.toml`).

- **Adding a pipeline always needs approval,** because its schedule file is in `.github/`. Later changes inside its
  folder don't, unless they change its README.
- **If approvals for `shared/` get tedious,** protect only the prd safety check and run settings.

## Conformance tests

Every pipeline, and each step in it, has the same shape:

| Part | Checks |
| --- | --- |
| Whole pipeline | Valid name, used everywhere. Required folders and nothing unexpected. README sections. A matching schedule file |
| Ingest | One standard entry point. Uses the shared runner. Has code tests and data checks |
| Transform | `stg`, `int` and `mrt` folders and prefixes. Has the `generate_schema_name` macro. Every `mrt__` table has a description and key tests |
| Export | Same as ingest, and only reads `mrt__` tables |

## Shared ingest and export code

Keep it thin. dlt already handles API requests, retries, paging, incremental loads, schema changes and writing to
each destination, so don't rebuild those.

- **Share the project's own rules:** dev and prd names, the block on writing to prd, connections, the load and export
  runners, saving raw files, and data checks such as not empty or too few rows.
- **Keep in each pipeline:** the source's address, paging, fields, keys and quirks.
- **Move code to `shared/`** once a second pipeline needs it.

To decide: where else reusable components make sense, and where the run settings and data checks go in `shared/`.

## GitHub Actions

```
.github/workflows/
  unit-tests.yml                 pytest, ruff, sqlfluff, dbt parse, conformance tests
  pr-checks.yml                  calls unit-tests on every pull request
  pr-manual-approval-gate.yml    owner's approval for protected files
  integration-tests.yml          runs all or part of a pipeline in dev
  run-ingest.yml                 data load (dlt)
  run-transform.yml              dbt models
  run-export.yml                 data export
  run-pipeline.yml               calls the three above, in order
  schedule-<pipeline>.yml        one per pipeline: its schedule and secrets, calls run-pipeline
```

- `integration-tests.yml` only calls the run actions, so it tests exactly what runs in prd.
- Evals: skipped for now. Add them only if a pipeline uses an LLM.

To sort out:

- **Testing a branch:** Google Cloud only accepts GitHub logins from `main`, so run integration tests from a laptop
  or Claude Code session for now. Changing this needs one Terraform change, ideally with a dev-only service account.
- **Approval gate:** check whether required reviewers work in a private repo on the current GitHub plan.

## Makefile

Each command has the same name as its GitHub Action, so an agent can run the same thing without pushing to GitHub:

```
make unit-tests
make integration-tests name=<pipeline>
make run-ingest name=<pipeline>
make run-transform name=<pipeline>
make run-export name=<pipeline>
make run-pipeline name=<pipeline>
```

- **The GitHub Actions call these commands**, so the two can't drift apart. A conformance test checks the names.
- **Commands use dev by default.** Only GitHub Actions on `main` can use prd.
- **No command** for `pr-checks` (use `make unit-tests`), the approval gate or the schedules. They only make sense
  in GitHub.

## Testing

Two kinds of test:

1. **Code checks** (`unit-tests`): fast, with no cloud access. Run on every pull request.
2. **Pipeline runs** (`integration-tests`): run the real pipeline in dev, or one step of it, before merging.

**Data checks are part of each step,** so they run every time the step does, in dev and prd. A step passes only if
its checks pass, and the next step starts only if the one before it passed.

| Step | Code checks | Data checks |
| --- | --- | --- |
| Ingest | pytest with a fake source and local DuckDB | Failed jobs, empty or incomplete data, schema changes |
| Transform | dbt parse, sqlfluff | dbt data tests, source freshness |
| Export | pytest with a fake mart and local DuckDB | Not empty, row count matches the mart |

- Follow dbt's and dlt's best practices and built-in options. To do: define a standard pattern for each step.
- **Ingest pytest covers** paging, no duplicates on a second run, incremental loads, and bad or missing source data.
- **dbt data tests:** unique and not null on every key, plus relationships and accepted values where they fit.
- **dbt unit tests** are for models with tricky logic. They need BigQuery, so they run with pipeline runs in dev, not
  with code checks or in prd.
- **Run a pipeline twice** when it's new or its loading logic changes, to check that there are no duplicates.
- A conformance test checks that every pipeline has its tests.

## Defaults

These apply to every pipeline. A README only mentions one when the pipeline does something different. They're the
target: the code is changed to match as each pipeline moves to the new structure.

| Topic | Default |
| --- | --- |
| **Loading** | Reload everything each run. Load only changes when a full reload is too slow or costly |
| **Empty or short loads** | Fail before replacing anything if a table is empty or below a set minimum |
| **History** | Keep only the latest data. Each README says so, or asks for a snapshot |
| **Duplicates** | Every model has a key tested as unique and not null, and a duplicate fails the run. Removing duplicates is a business rule, never silent |
| **Missing values** | Blanks become null in `stg`. Keep the row, don't fill in a value, and keep rows that don't match in a join. Labels such as "Unknown" are a business rule |
| **Schema changes** | New tables and columns are accepted. A changed column type fails the load |
| **Raw files** | Save the original for downloaded files. Don't for APIs |
| **File retention** | 180 days for everything in the bucket. Changing it needs Terraform |
| **Snapshot prefix** | `snp__`, such as `snp__trials` |
| **Dev run before merging** | Required when a change touches a pipeline's ingest, transform or export, or `shared/`. Run twice if the loading logic changed |
| **Materialization** | `stg` and `int` are views, `mrt` are tables. Incremental only when rebuilding is too slow or costly |

- **Ask about history for every pipeline before its first prd run,** because history that wasn't kept can't be rebuilt.
- **dlt setting for schema changes:** `{"tables": "evolve", "columns": "evolve", "data_type": "freeze"}`. With dlt's own
  default, text arriving in a number column goes to a new `<column>__v_text` column, and the original is left empty
  with no error.

## Anti-pattern: changing Terraform for each pipeline

**Rule:** adding, changing or removing a pipeline must never need a Terraform change. Terraform sets up the
project, bucket and permissions once. Pipeline code creates everything else.

**Why:** the repo owner applies Terraform by hand, so each change would block pipeline work.

**Now:**

- **Cloud Storage follows the rule.** The service account can create, change and delete folders anywhere in the
  one bucket (`<pipeline>/<env>/...`). Keep one bucket and add folders, not new buckets.
- **BigQuery breaks it.** `infrastructure/bigquery.tf` lists every pipeline's datasets, and
  `transform/macros/create_schema.sql` stops dbt from creating missing ones. The service account can already
  create datasets, and delete the ones it creates, so no new permissions are needed.

**To fix:**

1. Let dlt and dbt create the datasets, and remove the macro.
2. Set the region and the 30-day expiry for dev tables in code, because Terraform sets them today.
3. Take the datasets out of Terraform without deleting them (one time, applied by the repo owner).

## Pipeline names

Each pipeline has one name, used everywhere: code folders, dbt folders and tags, GitHub Actions files,
Cloud Storage folders and BigQuery datasets.

- **Format:** lowercase with underscores, such as `cms_medicare_ncd`. BigQuery datasets and Python packages
  don't allow hyphens.
- Only add to the name where needed, such as `__dev` for a dev dataset.
- A conformance test checks that the names match.

## Cloud Storage structure

```
<bucket>/
  <pipeline>/
    <dev or prd>/
      ingest/
        raw/<load date>/      original files, never edited
        src/<table>/          files dlt loads into the BigQuery src__ tables
      transform/              only if needed
        <src, stg, int or mrt>/
          <model group>/      optional, as in BigQuery
            <model>/          files a transformation step creates
      export/
        <export name>/        finished files
```

- **`transform/` is not needed today**, because dbt reads from and writes to BigQuery. Add it only for a step
  that creates files, such as parsing PDFs, processing images or extracting data with an LLM.
  Its folders match the BigQuery names: `mrt__eligibility__criteria` is `transform/mrt/eligibility/criteria/`.
- `src/` matches the `src__` tables, but not always row for row. For pipelines that only load changes, the
  files hold the latest changes and the table holds everything.
- dlt adds its own subfolder and `_dlt` files under `src/`.

## BigQuery structure

`__` separates levels, and `_` separates words within a name.

```
<project>/
  <pipeline>__<dev or prd>/
    src__<model>              source tables, loaded by dlt
    stg__<model>              dbt staging
    int__<model>              dbt intermediate, only if needed
    mrt__<model>              dbt marts
    snp__<model>              dbt snapshots, only if the pipeline keeps history
```

- **Model groups** are optional, for pipelines with many models: `<layer>__<group>__<model>`, such as
  `mrt__eligibility__criteria`.
- **dbt model names match the table names.** They only need to be unique within a pipeline, because each one is its
  own dbt project.
- **Nested data:** dlt also uses `__` for lists inside a table, such as `src__models__tags`.
- **dlt setting:** dlt changes `hugging_face__dev` to `hugging_face_dev` by default. Turn off
  `enable_dataset_name_normalization` to keep the name (not tested yet).

## dbt project structure

One dbt project per pipeline, plus a shared local package for reusable code:

```
shared/transform/             reusable code, no pipeline models
  dbt_project.yml             package name: shared
  macros/                     such as partial_date, the prd safety check and dataset naming
  tests/generic/              custom data tests any pipeline can use

pipelines/<pipeline>/transform/
  dbt_project.yml
  packages.yml                installs ../../../shared/transform
  models/
    stg/  int/  mrt/
```

- **Use shared code** with its package name, such as `{{ shared.partial_date('start_date') }}`.
- **Move code to `shared/transform/`** once a second pipeline needs it. Packages everyone needs, such as `dbt_utils`, go there too.
- **Each project needs its own short `generate_schema_name` macro** that calls the shared one, because dbt ignores
  the version in a package (tested). It names the datasets and triggers the check that blocks writing to prd from a
  laptop, so a conformance test must check it's there.
- **When `shared/transform/` changes,** pull request checks run for every pipeline.
- **A template** for new pipelines covers the settings each project repeats.
- **Combining pipelines:** one project can't `ref()` another's models. A new pipeline would read their `mrt__` tables
  as sources.

**Why:** pipelines stay isolated, so a broken one can't block the others.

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
