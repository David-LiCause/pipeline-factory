# Export

Sends finished `mrt__` tables somewhere else, with dlt. Only some pipelines have one. Start with `--add export`.
[`clinicaltrials_gov`](../../pipelines/clinicaltrials_gov/export/pipeline.py) is the example to copy from for Supabase.

- **Same shape as ingest:** `run(run)` in `export/__init__.py`, and `NAME` in `export/pipeline.py`.
- **Only read `mrt__` tables,** with `marts.read_mart()`. It refuses a query over 1 GiB.
- **Use a pipeline from `shared.export.runner`:** `csv_pipeline()` for a file in the bucket, or `postgres_pipeline()` for
  Supabase. Never call `dlt.pipeline()` yourself.
- **List the columns in the code,** so the export always has the same ones in the same order.
- **Stop if the mart is empty,** before writing anything, so the last export stays.
- **dlt adds two columns of its own** to what it sends, `_dlt_load_id` and `_dlt_id`.
- **Make reruns safe.** Running it twice must not duplicate rows.

## Setting up Supabase

Once, by the owner. Create a project on the free plan, then run this in its SQL editor with a long random password. The
login can create and own its own schemas, so exports never need the admin login.

```sql
create role pipeline_exporter with login password 'replace-me';
grant create on database postgres to pipeline_exporter;
grant pipeline_exporter to postgres;  -- lets you see the exported tables in the dashboard
```

Copy the **session pooler** connection string from the project's Connect panel, because GitHub can't reach the direct one.
Replace the user `postgres.<project>` with `pipeline_exporter.<project>`, and fill in the password. Save it as
`SUPABASE_DB_URL` in `.env`, and as a GitHub Actions secret for prd. Don't add the exported schemas to the project's
exposed API schemas.

Every connection to Supabase checks that the server is really Supabase, with the public certificate in
`shared/supabase-ca.crt`. It expires on April 26, 2031, and the file says where to download it.

An export stops if the database passes 400 MB, because the free plan stops at 500 MB.

**Before the first prd export,** give dev its own login. Dev and prd share one today, so a bug in a test could overwrite
prd tables.

### Supabase from a cloud session

Claude Code cloud sessions can't connect to a database, so GitHub sends the export from the branch:

1. Run ingest and transform in the session, so the `mrt__` tables are in dev.
2. Push the branch. Its name must start with `claude/`.
3. Start the export, wait for it to finish, then do it again to check that reruns are safe:
   `gh workflow run integration-tests.yml --ref main -f name=<pipeline> -f step=export -f branch=<branch>`
4. Compare the "rows sent" in each log with the mart's row count. `make metrics` can't see these runs, so link to them
   in the pull request and write "Not measured: ran in GitHub" for the export's cost.

Only do this for code you wrote or have read, because it runs with real logins.

## Tests

`tests/test_export.py` uses a made-up mart and a local destination: the `mart`, `bucket` and `supabase_db` fixtures in
`shared/testing.py`. Cover every row arriving, an empty mart, a second run, and each export rule in the README.
