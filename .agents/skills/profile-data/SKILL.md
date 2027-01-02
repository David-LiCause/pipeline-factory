---
name: profile-data
description: Explore a pipeline's loaded data in a notebook, draft the Data transform and Data export sections of its README, and list what the owner has to decide as Open questions. Use for a `profile-data` ticket, after the ingest step has run in dev.
---

# Profile data

Finds out what the data is really like, and turns each judgment call into a question for the owner. It never stops to ask:
questions are its output.

Read [`transform.md`](../../../standards/docs/transform.md#look-at-the-data-first), [`pipeline.md`](../../../standards/docs/pipeline.md),
[`process.md`](../../../standards/docs/process.md#open-questions), the README and the ticket. If nobody is there to answer, follow
[these rules](../../../standards/docs/process.md#when-nobody-is-there-to-answer).

**Before you start:** the source tables are in dev. The ingest pull request doesn't have to be merged.

## Steps

1. **Claim the ticket** ([how](../../../standards/docs/process.md#tickets)), starting from `main`.
2. **Write `notebooks/<pipeline>/profile.py`** from the template in
   [`bigquery-notebook`](../bigquery-notebook/SKILL.md), and follow its rules and
   [Without a browser](../bigquery-notebook/SKILL.md#without-a-browser). Give each check in `transform.md`, and each
   business question, its own section.
3. **Try to answer every business question** from the data. What gets in the way is usually the best question to ask.
4. **Draft the README's Data transform and Data export sections.** Every field has to be filled in, or the checks fail. If
   one depends on a question, write the suggested answer and mark it, such as `(T2)`.
5. **Add the limits of the source,** as a list at the end of the Data ingest introduction, just before its first entry:
   what the data can't tell a reader, and isn't a rule. Leave it out if there's nothing to say.
6. **Write the Open questions.** Put history first, because it's the one answer that can't be changed later. Then the ones
   that change what a reader would believe, and columns and formats last. Rerun each number before you write it down.
7. **Name the notebook's sections after the questions,** so the interview can go through both together.
8. **Run `make unit-tests`,** then open the pull request with the `waiting-for-owner` label. List the smaller choices you
   made yourself.

## A good question

- **Good:** "41 titles say RETIRED, but only 12 have a termination date. How should retired policies be handled?" It has
  evidence, and a wrong answer would mislead someone.
- **Weak:** "Should a policy count once per category?" when any other answer would lose data. Decide it, and list it in the
  pull request.

End with the number of questions, and that the next step is `define-business-rules`, with the owner.
