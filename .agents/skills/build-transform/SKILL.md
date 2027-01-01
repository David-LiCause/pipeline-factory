---
name: build-transform
description: Build or change the dbt models of a pipeline, so its marts match the Data transform section of its README. Tests every rule, runs it in dev and opens a pull request. Use for a `build-transform` ticket, or when a mart doesn't match the README.
---

# Build transform

Makes `transform/` match the README's Data transform section. One ticket, one pull request.

Read [`transform.md`](../../../standards/docs/transform.md), [`testing.md`](../../../standards/docs/testing.md), the pipeline's README and the ticket. If nobody is
there to answer, follow [these rules](../../../standards/docs/process.md#when-nobody-is-there-to-answer).

**Before you start:** the business rules and all ingest pull requests are merged, the README has no Open questions, and dev
has the source tables. If they've expired, run ingest in dev again.

## Steps

1. **Claim the ticket** ([how](../../../standards/docs/process.md#tickets)).
2. **If the models exist,** follow [Changing an existing pipeline](../../../standards/docs/process.md#changing-an-existing-pipeline) too. Run
   `main`'s version in dev first.
3. **Add the missing files:** `uv run python standards/templates/new_pipeline.py <name> --add transform`
4. **Write a test for each rule first,** and see it fail for the right reason.
5. **Write the models** until they pass: `make run-transform name=<pipeline>`. Then run
   `make integration-tests name=<pipeline> step=transform`.
6. **Look at the output yourself.** Check the row counts against the source, find each odd case that the rules mention, and
   answer every business question with a query on the marts.
7. **If the README has no export,** set its status to `built`.
8. **Check everything:** `make unit-tests`, then `make metrics name=<pipeline>`.
9. **Open the pull request** with its template: every transform rule's status and test, the row counts, example rows with
   the odd cases, and the metrics.

## Don't stop halfway

A rule that can't be built is Blocked, and a surprise in the data is Needs decision. Build everything else.
