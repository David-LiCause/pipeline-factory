---
name: define-intent
description: Start a new pipeline, or change what an existing one is for. Interviews the owner on the purpose, business questions and source, then opens a pull request with the README and creates the ingest and profile tickets. Use when the owner has an idea for a pipeline, a new source, or a new purpose for one.
---

# Define intent

Turns an idea into a README with its Intent and Data ingest sections. Writes no pipeline code.

Read [`pipeline.md`](../../../standards/docs/pipeline.md) for the README format, [`defaults.md`](../../../standards/docs/defaults.md) and
[`process.md`](../../../standards/docs/process.md). If the pipeline exists, read its README, and stop if it has open tickets or pull
requests.

## 1. Interview: what it's for

One topic at a time, and wait for each answer. Don't show tables, files or ideas for models yet, or the intent ends up
describing the source, not what the owner needs.

1. What would you do with this data that you can't do now?
2. Who or what uses it: you, an app, another pipeline?
3. Which 2–4 questions must it answer, and what would a good answer look like?
4. Is it about how things are now, or how they change?
5. How up to date must it be, and what happens if it's late?
6. What mistake would make it useless or misleading?

**Never fill in an answer the owner didn't give.** If an answer is vague, suggest a sharper one and ask.

## 2. Look at the real source

Read its docs and data dictionary, and get a small sample. Note the size, rate limits, update schedule, license and login.
**Stop and say so** if it can't answer one of the business questions, or if its terms don't allow this use.

## 3. Interview: what to load

Ask with what you found, and suggest an answer:
- which tables, and what one row is in each
- whether to keep history, because it can't be rebuilt later
- how few rows is too few
- anything where the default doesn't fit

Only ask what would change the output. For example:
- **Good:** "Downloads only cover the last 30 days, and each load replaces the last. Do you want to see change over time?"
- **Weak:** "Should it load every Monday?" when nothing suggests another day.

## 4. Write the README

```sh
uv run python standards/templates/new_pipeline.py <name> --add readme
```

Fill it in and run `make conformance-tests`. Leave out limits of the source: `profile-data` adds them after exploring the
data. Show the owner the whole README and wait for a clear yes. Silence, or an answer to something else, isn't one.

## 5. Hand over

1. Open the pull request.
2. Show the owner the tickets that `process.md` lists for this skill, and wait for a yes before you create them.

End with what the owner does next: merge the pull request. If the source needs a login, tell them how to
[set it up](../../../standards/docs/process.md#logins) first, because building can start once it's merged.
