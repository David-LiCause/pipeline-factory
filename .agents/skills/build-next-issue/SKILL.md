---
name: build-next-issue
description: Make the changes the owner asked for on open pull requests or, if there are none, build the next ready `[AI]` ticket and open its pull request. Runs unattended, or as a dry run that changes nothing. Use when a scheduled task or the owner asks to build the next issue.
---

# Build next issue

One run ends with either the changes the owner asked for, or one new pull request. Never both.

Read [`process.md`](../../../standards/docs/process.md), above all
[Automation](../../../standards/docs/process.md#automation) and
[When nobody is there to answer](../../../standards/docs/process.md#when-nobody-is-there-to-answer). They apply to the whole run,
including the skill that the ticket names.

**For a dry run,** do step 1, say what you would do in each of the others, and stop. Change nothing.

## 1. See what's next

```sh
git fetch --prune origin
uv run python .agents/skills/build-next-issue/next_ticket.py
```

It applies the picking rules and changes nothing. Go by its answer, and don't pick another ticket yourself. If it looks
wrong, say so in the report.

## 2. Make the changes the owner asked for

For each pull request in `changes_requested`, follow
[Updating an open pull request](../../../standards/docs/process.md#updating-an-open-pull-request) and the skill its ticket
names. **If there were any, go to step 4.**

## 3. Build one ticket

If `next` is empty, go to step 4. Otherwise, use the `branch` and `base` it gives:

1. **[Claim it](../../../standards/docs/process.md#claiming-a-ticket).** If someone else has it, go back to step 1, once.
2. **Run the ticket's skill.** It's claimed already, so skip that step of it.
3. **Open the pull request** from its [template](../../../.github/pull_request_template.md), with that `base`, and wait for the
   checks. If one still fails after a real effort, or a dev run does, leave it at 🔴 and say what's wrong.

The `Human approval to merge to main` and `Human review of protected files` checks wait for the owner, so never wait for
them, try to fix them or approve them.

## 4. Report

In a few lines:
- what you built or changed, its dev runs and their cost
- what's waiting for the owner, in the order to merge it
- which tickets were skipped, and why
- anything that was refused
