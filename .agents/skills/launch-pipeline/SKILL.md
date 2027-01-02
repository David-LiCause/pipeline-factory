---
name: launch-pipeline
description: Launch a finished pipeline in prd with the owner. Adds its schedule file, checks the first prd run, which the owner starts, then turns the schedule on. Use when a pipeline is built and the owner wants it running in prd.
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

## 1. Add the schedule file

```sh
uv run python standards/templates/new_pipeline.py <name> --add schedule
```

It has no `schedule:` block yet, on purpose: merging one turns it on. If the pipeline has its own login, pass it on as
[Logins](../../../standards/docs/process.md#logins) says, and check its name with `gh secret list`. Open the pull request, and wait for the
owner to merge it.

## 2. First prd run

1. Ask the owner to start it: `gh workflow run schedule-<name>.yml`
2. When it's done, check its data, read-only, with [this list](../../../standards/docs/process.md#launching).

**If it fails or looks wrong,** stop and use `debug-pipeline`.

## 3. Turn the schedule on

Open a second pull request that adds the README's time as a `schedule:` block. Update the README's `**Schedule:**` line if
it says it isn't turned on.

Merging it turns the schedule on. Tell the owner when the first scheduled run is due, and
[how to stop it](../../../standards/docs/process.md#launching).
