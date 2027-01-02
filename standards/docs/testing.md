# Testing

| | What it runs | When |
| --- | --- | --- |
| **Code checks** | `make unit-tests`: everything that needs no Google Cloud access | Before every push. Also on every pull request, as six checks |
| **Dev runs** | `make integration-tests name=<pipeline>`: the real pipeline, in dev | Before merging a change to a pipeline's ingest, transform or export, or to `shared/` |
| **Data checks** | Row counts, type changes, dbt's tests, source freshness | Part of each step, so every run, in dev and prd |

A step passes only if its data checks pass, and the next one starts only if it passed. There are no evals. Add them only if
a pipeline uses an LLM.

The web app shows these as three tabs:

- **Unit tests:** the Python tests of `ingest/` and `export/`, on made-up data.
- **Data tests:** dbt's tests. Data tests check the real tables, and dbt's unit tests check the SQL on made-up rows. Both
  need BigQuery, so they run with the transform step, not in `make unit-tests`. dbt's unit tests are skipped in prd.
- **Integration tests:** one integration test is one real run of the whole pipeline in dev. It passes if every step does.

## Commands

Each command has the same name as its GitHub Actions workflow, which calls it, so the two can't drift apart. They all use
dev unless told otherwise, and only GitHub Actions on `main` can use prd.

| Command | What it does |
| --- | --- |
| `make unit-tests` | `lint`, `pytest`, `dbt-checks`, `conformance-tests`, `web-checks`, which needs Node.js, and `security`, which also needs gitleaks. Each also works alone, and is its own check on a pull request. `-k` shows every failure, not only the first |
| `make security` | Scans for [security problems](../../AGENTS.md#security) |
| `make install-hooks` | Once per clone: scans each commit for secrets before it's made |
| `make run-ingest name=<pipeline>` | Loads the source tables. `limit=3` loads 3 pages into a local file instead |
| `make run-transform name=<pipeline>` | Builds and tests the dbt models |
| `make run-export name=<pipeline>` | Sends the marts somewhere else |
| `make run-pipeline name=<pipeline>` | All three, in order |
| `make integration-tests name=<pipeline>` | The same, always in dev. `step=ingest` runs one step, and `twice=1` runs it again |
| `make metrics name=<pipeline>` | Cost and test coverage, for the pull request |
| `make save-metrics` | Saves every pipeline's test coverage. `name=<pipeline>` saves one. [Only for GitHub](#saved-results) |
| `make compare name=<pipeline> since=<time>` | What changed in its dev tables since then. See [below](#before-and-after) |
| `make app` | Starts the web app on this machine, with no login needed. Ctrl+C stops it |

`full=1` drops saved state and redoes everything.

**Without a partner:** the parts of `unit-tests`, `install-hooks`, `metrics`, `compare` and `app` have no workflow.
`pr-checks.yml`, the approval gate and the schedules have no command, because they only make sense in GitHub.

## Dev runs

- **Run it twice** (`twice=1`) if the pipeline is new or its loading changed, to check that nothing is duplicated.
- **Run them from a laptop or a Claude Code session.** Google Cloud only accepts GitHub logins from `main`, so
  `integration-tests.yml` can't test a branch, except
  [an export](export.md#supabase-from-a-cloud-session). It tests merged code in dev: the whole pipeline, or one step with
  `-f step=ingest`, `transform` or `export`. Each `run-` workflow also has a **Run workflow** button, always in dev.
- **One branch at a time per pipeline.** They all share its dev dataset.
- **All queries share about 30 GiB a day.** If a limit refuses a query, stop and say so. Don't retry or split it up.

## Before and after

`make compare` shows what a change did to the data: added and removed columns, row counts, and which columns have
different values. It reads dev, and never changes it.

- **One pipeline, two moments:** `make compare name=<pipeline> since=2027-01-01T15:00`. Use a time after `main`'s code ran in
  dev and before the branch's did, up to 7 days ago.
- **Two tables:** `make compare tables="<old dataset>.<table>=<new dataset>.<table>"`, with a space between pairs. Use it
  when code moves. It fails if anything differs.
- **`ignore=<column>,<column>`** leaves out columns that change on every run. dlt's own ones are always left out.
- **It can't see** views, or the earlier version of a table that was dropped, which an ingest run with `full=1` does.

## Conformance tests

They check that every pipeline has the same shape: names, folders, README format, entry points, prefixes, tested keys,
and its schedule. Once a README says `status: built`, they also compare it with the code. They don't check whether a
business rule is right, or whether a test is any good.

Fix the pipeline, not the test. If a standard is wrong, change it in its own pull request.

## Cost and coverage

Run `make metrics name=<pipeline>` after a dev run, on the same machine, and paste the table into the pull request.
It's required whenever a pipeline changes. Fill in "Before" from the pipeline's last one, and "Target" from the ticket or the
README. For anything not run, write "Not run: <why>".

| Number | How it's measured |
| --- | --- |
| **Cost per run** | What BigQuery billed for the pipeline's own queries during each step's last dev run, at $6.25 per TiB. It only covers BigQuery queries for now, and leaves out storage, GitHub minutes, Supabase, paid sources and the free 1 TiB a month |
| **Python coverage** | Lines of `ingest/` and `export/` that the tests run |
| **Models tested** | dbt models and snapshots with at least one data or unit test |
| **Keys tested** | dbt models and snapshots with a key tested as unique and not null |

No targets are set yet, so "Target" is usually "None". For `shared/`, `make metrics name=shared` shows Python coverage only.

### Saved results

GitHub saves results from `main` to Supabase, for the web app. Nothing is saved from a laptop.

- **Cost:** the `run-` workflows save each step's status, time and cost, in dev and prd, even if the step fails. If saving
  fails, the run only prints a warning.
- **Coverage:** `save-metrics.yml` saves it on each merge to `main`.
- **Integration tests:** the app works these out from the steps saved for cost, in dev only. A step run on its own doesn't
  count as a pass. Data tests only saves how many models have tests, not whether the tests passed.
- **An unmerged branch's export isn't saved,** because its code must not get the login. The login is in the `metrics`
  environment on GitHub, which only `main` can use.

## Logs

Anyone can read the logs once the repo is public. GitHub hides the values of secrets, but nothing else.

- Print row counts, table names and sizes. Never rows, settings or error details that include a login.
- Never upload `target/`, `.dlt/` or logs as artifacts. They hold the project ID.
