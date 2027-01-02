---
name: build-export
description: Build or change the export step of a pipeline, so what it sends matches the Data export section of its README. Tests it, runs it in dev and opens a pull request. Use for a `build-export` ticket, or when an exported file or table doesn't match the README.
---

# Build export

Makes `export/` match the README's Data export section. One ticket, one pull request.

Read [`export.md`](../../../standards/docs/export.md), [`testing.md`](../../../standards/docs/testing.md), the pipeline's README and the ticket. If nobody is there
to answer, follow [these rules](../../../standards/docs/process.md#when-nobody-is-there-to-answer).

**Before you start:** the `mrt__` tables it reads are in dev, and every setting it needs is in the environment.

## Steps

1. **Claim the ticket** ([how, and which branch to start from](../../../standards/docs/process.md#tickets)).
2. **If the code exists,** follow [Changing an existing pipeline](../../../standards/docs/process.md#changing-an-existing-pipeline) too. Keep a
   copy of what `main`'s version sends in dev, to compare with.
3. **Add the missing files:** `uv run python standards/templates/new_pipeline.py <name> --add export`
4. **Write the tests first,** one for each rule and each case in `export.md`. See them fail for the right reason.
5. **Write the export** until they pass.
6. **Run it in dev:** `make integration-tests name=<pipeline> step=export twice=1`. Compare the row count with the mart
   after each run, and open the result as its reader would. For Supabase in a Claude Code cloud session,
   [run it in GitHub](../../../standards/docs/export.md#supabase-from-a-cloud-session) instead.
7. **Set the README's status to `built`,** unless a rule is Blocked.
8. **Check everything:** `make unit-tests`, then `make metrics name=<pipeline>`.
9. **Open the pull request** with its template: every export rule's status, the row counts of the mart and both runs, and
   the metrics. If it's built on the transform branch, say to merge that one first.

## Stop and ask if

- the destination's login is missing or refused. In a cloud session, Supabase's is meant to be missing
- the README doesn't say who reads the export, and the format depends on it

If the export would pass a size limit, mark the rule Blocked. Don't send part of the data.
