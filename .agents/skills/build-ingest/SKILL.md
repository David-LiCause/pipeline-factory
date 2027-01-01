---
name: build-ingest
description: Build or change the ingest step of a pipeline, so its source tables match the Data ingest section of its README. Tests it, runs it in dev and opens a pull request. Use for a `build-ingest` ticket, or when loaded data doesn't match the README.
---

# Build ingest

Makes `ingest/` match the README's Data ingest section. One ticket, one pull request.

Read [`ingest.md`](../../../standards/docs/ingest.md), [`testing.md`](../../../standards/docs/testing.md), the pipeline's README and the ticket. If nobody is
there to answer, follow [these rules](../../../standards/docs/process.md#when-nobody-is-there-to-answer).

**Before you start:** the README on `main` has Data ingest, and every setting it needs is in the environment.

## Steps

1. **Claim the ticket** ([how](../../../standards/docs/process.md#tickets)).
2. **If the code exists,** follow [Changing an existing pipeline](../../../standards/docs/process.md#changing-an-existing-pipeline) too. Run
   `main`'s version in dev first.
3. **Add the missing files:** `uv run python standards/templates/new_pipeline.py <name> --add ingest`
4. **Look at the real source** before writing for it. Check that it still matches the README.
5. **Write the tests first,** one for each rule and each case in `ingest.md`. See them fail for the right reason.
6. **Write the load** until they pass.
7. **Try a small load:** `make run-ingest name=<pipeline> limit=3`
8. **Run it in dev:** `make integration-tests name=<pipeline> step=ingest twice=1`. Compare the row counts of both runs with
   each other and with the source.
9. **Check everything:** `make unit-tests`, then `make metrics name=<pipeline>`.
10. **Open the pull request** with its template: every ingest rule's status, both runs' row counts, and the metrics.

## Stop and ask if

- a login is missing or refused
- the source differs from the README in a way that changes the output
- the load would use up much of the daily query limit
