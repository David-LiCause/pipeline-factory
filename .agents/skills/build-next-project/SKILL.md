---
name: build-next-project
description: Run all the build skills that are ready for one pipeline, in order, and stop at the business rules interview or the owner's review. Part 1 is build-ingest and profile-data, and part 2 is build-transform and build-export. Use when the owner asks to build or continue a pipeline, or for a dry run of it.
---

# Build next project

Builds one pipeline as far as it can go without the owner. Run it again after the interview, or once its pull requests are
merged.

It follows [`build-next-issue`](../build-next-issue/SKILL.md), so read that first, with the standards it names. Only the owner
starts this skill.

| Part | Starts when | Runs | Then |
| --- | --- | --- | --- |
| 1 | The intent pull request is merged | `build-ingest`, then `profile-data` | Stops for the interview |
| 2 | The business rules pull request and all ingest pull requests are merged | `build-transform`, then `build-export` if there's a ticket | Stops for the owner's review |

## Steps

1. **See which part is next.** Leave out the name to take the oldest pipeline that can start:
   ```sh
   git fetch --prune origin
   uv run python .agents/skills/build-next-issue/next_ticket.py --project <pipeline>
   ```
   **For a dry run,** say what you would do, and stop here.
2. **If there are `changes_requested`,** make them with step 2 of `build-next-issue`, and see
   [below](#when-a-review-changes-the-first-one). Then run the command again.
3. **Build `next`** with step 3 of `build-next-issue`. If it's empty, say what's in `waiting_for` and stop.
4. **Decide whether to go on to the next ticket in `then`.** Don't wait for a merge, but stop if:
   - the first pull request is 🔴: such as a failed check or dev run, a Blocked rule or an unmet acceptance criterion
   - it has a Needs decision rule whose answer could change a table that the next skill reads
5. **Run the command again,** and build what it gives if it's still in the same part. Stop after that part, even if the next
   one could start.

## When a review changes the first one

Update it and run it in dev again. Then, if that changed a column, a row count or a value that the second one reads:
- **Profile:** rerun the numbers in its questions, and correct any that moved.
- **Export:** merge the transform branch in, then run the export again.

## Report

Use [the same report](../build-next-issue/SKILL.md#4-report), for this pipeline only. Add which part ran, and what the
owner does next: the interview, or the order to merge in, transform before export.
