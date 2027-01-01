---
name: debug-pipeline
description: Find out why a pipeline run failed or why its data looks wrong, then hand over to the right skill with a ticket. Changes no code or data itself. Use when a run failed, a schedule stopped, or a table, file or number looks wrong.
---

# Debug pipeline

Finds the cause and hands it over. **It changes nothing itself:** no code, no README, no prd data, no schedule.

Read the pipeline's README, [`process.md`](../../../standards/docs/process.md) and [`testing.md`](../../../standards/docs/testing.md).

## 1. Say what's wrong

One sentence: what happened, what should have happened, and where you saw it. For wrong data, get one real example row.

## 2. Find the first step that went wrong

Later errors are often only a result of the first.

- **A failed run:** `gh run list --workflow schedule-<name>.yml`, then `gh run view <id> --log-failed`.
- **No run at all:** `gh workflow list --all` shows whether the schedule was turned off, and by whom.
- **Wrong data:** follow the example row back from the export to `mrt__`, `stg__` and `src__`, then to the source. Use
  read-only queries, as [`bigquery-notebook`](../bigquery-notebook/SKILL.md) does. Find the first place it's wrong.
- **When it started:** compare with the last good run, and with what was merged in between.

## 3. Reproduce it in dev

Use the code on `main`. If another ticket is using this pipeline's dev dataset, wait for it. If it doesn't happen in dev,
say so, and say what's different.

## 4. Pick one cause

| Cause | Hand over to |
| --- | --- |
| Temporary, such as a source that was down | The owner reruns it: `gh run rerun <id> --failed` |
| The code doesn't match the README | A ticket for that step's build skill, with the failing example to turn into a test |
| The README is wrong, or doesn't say | A ticket for `define-business-rules`, with the question and a suggestion |
| A login, a permission or Google Cloud | A `[Human]` ticket with the exact steps |
| `shared/` or a standard | A `[Human]` ticket, because every pipeline is affected |

If the evidence fits two causes, say so, and say what would tell them apart. Don't guess.

## 5. Report, and open the ticket

Show the owner the ticket before you create it. It says:
- what's wrong, the cause and the evidence
- **whether prd data is wrong now,** since when, and what reads it
- whether to turn the schedule off until it's fixed, with the command. The owner decides
- whether it needs a full reload after the fix
