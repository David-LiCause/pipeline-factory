---
name: build-next-issue
description: Make the changes the owner asked for on open pull requests or, if there are none, build the next ready `[AI]` ticket and open its pull request. Also reports schedules that stopped or failed. Runs unattended, or as a dry run that changes nothing. Use when a scheduled task or the owner asks to build the next issue.
---

# Build next issue

One run ends with either the changes the owner asked for, or one new pull request. Never both.

Read [`process.md`](../../../standards/docs/process.md), above all
[Automation](../../../standards/docs/process.md#automation) and
[When nobody is there to answer](../../../standards/docs/process.md#when-nobody-is-there-to-answer). They apply to the whole run,
including the skill that the ticket names.

Use `gh api` with REST paths, such as `gh api repos/{owner}/{repo}/pulls`, typed as written. `gh pr` and `gh issue` don't
work in cloud sessions.

**For a dry run,** do step 1, say what you would do in each of the others, and stop. Change nothing.

## 1. See what's next

```sh
git fetch --prune origin
uv run python .agents/skills/build-next-issue/next_ticket.py
```

It applies the picking rules and changes nothing. Go by its answer, and don't pick another ticket yourself. If it looks
wrong, say so in the report.

## 2. Report schedule problems

For each of `schedule_problems` with no `ticket` yet, open one from
[`human-task.md`](../../../.github/ISSUE_TEMPLATE/human-task.md), with the `title` and `fix` it gives. Never turn a schedule on
or rerun it yourself.

## 3. Update the open pull requests

For each open one whose branch starts with `claude/`, unless it's labeled `waiting-for-owner`:

1. **Fix the base.** If the branch it was built on is merged, its base should be `main`. If that one was closed without
   merging, leave this one alone and say so in the report.
2. **Merge the base in,** if it's behind. Never rebase or force-push.
3. **Make the changes in `changes_requested`.** Follow the skill its ticket names, rerun what the change affects, and
   update the description. Then answer each comment, saying what you did. If one can't be done, or needs a decision, say why.
4. **If anything changed,** run `make unit-tests`, push and wait for the checks.

**If there were any `changes_requested`, go to step 6.**

## 4. Ask about work that was turned down

For each ticket in `ask_why`, comment with the closed pull request's number and ask what should be different. Add the
`blocked` label. Ask the owner to answer there, and then remove the label.

## 5. Build one ticket

If `next` is empty, go to step 6. Otherwise, use the `branch` and `base` it gives:

1. **Claim it:**
   ```sh
   git switch -c <branch> origin/<base>        # if carry_on is true: git switch <branch>
   git commit --allow-empty -m "Claim #<ticket>"
   git push -u origin <branch>
   uv run python .agents/skills/build-next-issue/next_ticket.py --claimed <ticket>
   ```
   The last command waits a minute, to see whether another session claimed the same pipeline. If the push is refused, or
   it says `"keep": false`, don't start. Go back to step 1, once.
2. **Run the ticket's skill.** It's claimed already, so skip that step of it.
3. **Open the pull request** from its [template](../../../.github/pull_request_template.md), with that `base`, and wait for the
   checks. If one still fails after a real effort, or a dev run does, leave it at 🔴 and say what's wrong.

Two checks wait for the owner, so never try to fix them: `Open questions` on a profile pull request, and `Manual approval`.

## 6. Report

In a few lines:
- what you built or changed, its dev runs and their cost
- what's waiting for the owner, in the order to merge it
- which tickets were skipped, and why
- schedule problems, and anything that was refused
