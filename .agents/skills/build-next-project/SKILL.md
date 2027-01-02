---
name: build-next-project
description: Run all the build skills that are ready for one pipeline, in order, and stop at the business rules interview or the owner's review. Part 1 is build-ingest and profile-data, and part 2 is build-transform and build-export. Use when the owner asks to build or continue a pipeline, or for a dry run of it.
---

# Build next project

Builds one pipeline as far as it can go without the owner. Run it again after the interview, or once its pull requests are
merged.

**You only coordinate.** Each round of work runs [`build-next-issue`](../build-next-issue/SKILL.md) in a new subtask (a
subagent), so that every ticket starts with a clean context. Never build, fix or profile anything in this thread, even if
it looks small. Only the owner starts this skill.

| Part | Starts when | Runs | Then |
| --- | --- | --- | --- |
| 1 | The intent pull request is merged | `build-ingest`, then `profile-data` | Stops for the interview |
| 2 | The business rules pull request and all ingest pull requests are merged | `build-transform`, then `build-export` if there's a ticket | Stops for the owner's review |

## Steps

1. **See what's next.** Leave out the name to take the oldest pipeline that can start, then use that name from here on:
   ```sh
   git fetch --prune origin
   uv run python .agents/skills/build-next-issue/next_ticket.py --project <pipeline>
   ```
   **For a dry run,** say what you would do, and stop here.
2. **Stop if there's nothing to do:** `changes_requested` and `next` are both empty, so say what's in `waiting_for`. Stop
   too if `next` is in a later part than the one you started.
3. **Start one subtask,** with the [prompt below](#the-subtask), and wait for it to finish. Give it the `changes_requested`
   if there are any, and otherwise `next`. Only run one at a time, because they share a checkout and a dev dataset. If you can't start subtasks, say so and stop.
4. **Check its result** on GitHub, not only in its report: read the pull request's description and checks. Stop if:
   - it opened or updated no pull request, or left the ticket `blocked`
   - the pull request is 🔴: such as a failed check or dev run, a Blocked rule or an unmet acceptance criterion
   - it has a Needs decision rule whose answer could change a table that the next skill reads
5. **Go back to step 1.** Don't wait for a merge. Stop if it gives the same work again, instead of retrying it.

## The subtask

Give it only this, filled in. It reads everything else itself:

```
Run the build-next-issue skill once, for <pipeline> only: <ticket #N, or the changes requested on pull request #N>.
In its step 1, add `--project <pipeline>` to the command. If that gives different work, stop and say so.
Nobody can answer questions, so follow "When nobody is there to answer" in standards/docs/process.md.
Wait for dev runs and checks to finish before you end, except the two checks that wait for the owner. Don't start another ticket or subtask.
End with the skill's report, and the pull request's number and status (🟢, 🟡 or 🔴).
```

For requested changes, also paste the section below. If several pull requests have some, list them all in one subtask.

## When a review changes the first one

Update it and run it in dev again. Then, if that changed a column, a row count or a value that the second one reads:
- **Profile:** rerun the numbers in its questions, and correct any that moved.
- **Export:** merge the transform branch in, then run the export again.

## Report

Put the subtasks' reports together into [one](../build-next-issue/SKILL.md#4-report), for this pipeline only.
Add which part ran, and what the owner does next: the interview, or the order to merge in, transform before export.
