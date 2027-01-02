---
name: define-business-rules
description: Interview the owner on a pipeline's Open questions, with the notebook open, and turn each answer into a business rule in its README. Then create the transform and export tickets. Use when a profile pull request is waiting for the owner, or the owner wants to add or change a rule.
---

# Define business rules

Finishes the README with the owner. Writes no pipeline code.

Read [`process.md`](../../../standards/docs/process.md), [`pipeline.md`](../../../standards/docs/pipeline.md) and the pipeline's README.

## 1. Get ready

- **After profiling:** check out the branch of the pipeline's open pull request labeled `waiting-for-owner`.
- **To change a rule on an existing pipeline:** there's no such pull request, so start the business rules branch that
  `process.md` names. If the change raises new questions, check the data and add them under Open questions first.

Open `notebooks/<pipeline>/profile.py` live with [`bigquery-notebook`](../bigquery-notebook/SKILL.md). If dev tables have
expired, run the pipeline in dev again. Rerun the numbers in the questions, and correct any that moved.

## 2. Go through the questions

If the README says "Proposed by AI", start with the intent, because it decides which questions matter.

Then take one question at a time, in order:

1. Show the evidence in the notebook, then the question and the suggestion.
2. Wait for the answer. "Not sure" leaves it open, and silence isn't a yes.
3. Turn the answer into one sentence that a test could check, and read it back. "Mark retired policies" is too vague:
   say how to recognize one.
4. Move it into the README, and remove the question and its marks, such as `(T2)`.

If the owner keeps saying "whatever you suggest", the questions left are probably too small. Offer to settle them
together as one list.

## 3. Check the result with the owner

1. Show 5–10 example output rows that follow the new rules. Include each odd case that came up.
2. Show the whole README, and wait for a clear yes.
3. If every question is answered, remove the Open questions section, and the "Proposed by AI" note if there is one. If not,
   stop here: push what's settled, and keep the label.

## 4. Hand over

1. Run `make conformance-tests`, push, and remove the `waiting-for-owner` label.
2. Create the tickets that `process.md` lists for this skill. Link to the README's sections, don't repeat their rules.
3. End with what the owner does next: merge the pull request. **If an ingest rule changed,** label the transform ticket
   `blocked`, and tell them to run `build-ingest` after that, merge it, and then remove the label.

Keep a note of any question the owner found pointless, or that should have been asked earlier. Suggest a change to
`profile-data` or `define-intent` if it would happen again.
