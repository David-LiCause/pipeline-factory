---
name: launch-pipeline
description: Launch a finished pipeline in prd with the owner. Adds its schedule file, checks the first prd runs that the owner starts, then turns the schedule on. Use when a pipeline is built and the owner wants it running in prd.
---

# Launch pipeline

Takes a finished pipeline to a schedule in prd. **The owner starts every prd run.** Give the command and wait. Never run it
yourself.

Read [`process.md`](../../../standards/docs/process.md), [`testing.md`](../../../standards/docs/testing.md#logs) and the pipeline's README.

**Before you start,** check all of these, and stop if one isn't true:
- the README on `main` says `built`, and every rule was Met in its pull requests
- no other tickets or pull requests are open for this pipeline
- it has run in dev, twice, with the code that's on `main`
- the owner is here

## 1. Ask about history once more

Say what this pipeline keeps and what it loses with each run, and wait for an answer. If it should change, stop and use
`define-business-rules`.

## 2. Add the schedule file

```sh
uv run python standards/templates/new_pipeline.py <name> --add schedule
```

It has no `schedule:` block yet, on purpose: merging one turns it on. If the pipeline has its own login, pass it on as
[Logins](../../../standards/docs/process.md#logins) says, and check its name with `gh secret list`. Open the pull request, and wait for the
owner to merge it.

## 3. First prd runs

The owner starts each one. Check it before giving the next command:

| Run | Command | Should happen |
| --- | --- | --- |
| 1 | `gh workflow run schedule-<name>.yml` | Loads, builds and exports everything |
| 2 | The same | Nothing is duplicated |
| 3 | The same, with `-f full=true` | Reloads everything, and nothing is duplicated |

**Check, read-only:**
- **BigQuery:** the `__prd` dataset is in the right region and no table expires. Keys are unique. Row counts are close to
  dev's, and any difference is the source changing.
- **`_dlt_loads`:** every status is 0.
- **Snapshots:** run 3 kept every version from run 1.
- **Bucket and export:** the files or tables are there, with the same rows as the mart.
- **Log:** no rows, settings or logins.

**If a run fails or looks wrong,** stop and use `debug-pipeline`. If the Google login fails, nothing has been written:
check `id-token: write`, then have the owner set the `GCP_LOGIN_PROVIDER` and `GCP_SERVICE_ACCOUNT` secrets again.

## 4. Turn the schedule on

Open a second pull request that adds the README's time as a `schedule:` block. Use a minute away from the hour, because
GitHub delays or drops runs on it. Update the README's `**Schedule:**` line if it says it isn't turned on.

Merging it turns the schedule on. Tell the owner:
- GitHub emails failed runs to whoever last changed the schedule, if their notification settings allow it
- in a public repo, GitHub turns schedules off after 60 days without activity: `gh workflow enable schedule-<name>.yml`
- to stop it: `gh workflow disable schedule-<name>.yml`

**It's launched once the first scheduled run passes.** Check that run, or say when it's due and how to check it. Then the
owner closes the launch ticket.
