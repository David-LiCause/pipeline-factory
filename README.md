# pipeline-factory
Personal software factory for building data pipelines. 

## Running a pipeline

Copy `.env.example` to `.env` and fill it in, then log in once with `gcloud auth application-default login`.
Your Google account needs permission to act as the agent service account.

```sh
uv run python -m pipelines.cms_medicare_ncd            # load into dev
uv run python -m pipelines.clinicaltrials_gov --full   # drop saved state and reload everything
uv run python -m pipelines.hugging_face --limit 3      # 3 pages into a local DuckDB file
uv run pytest                                          # tests, with no Google Cloud access
```

In a Claude Code cloud session, skip the `.env` file and the login. Set `GCP_PROJECT_ID` and `GCP_BUCKET` as
environment variables, and add the service account key as a **network secret** for `bigquery.googleapis.com` and
`storage.googleapis.com`. A proxy adds the login to each request, so the code only holds a placeholder. The
Supabase export hasn't been tested there.

Prod is loaded and exported only by the scheduled GitHub Actions workflows on `main`.

## Building the dbt models

The dbt project in `transform/` turns each pipeline's raw tables into marts. Load the pipeline first, then:

```sh
cd transform
uv run dbt deps                                                       # once, to install packages
uv run --env-file ../.env dbt build --select tag:cms_medicare_ncd     # build and test one pipeline in dev
uv run --env-file ../.env dbt build --select tag:clinicaltrials_gov --full-refresh   # after a --full load
uv run sqlfluff lint .                                                # check the SQL style
```

Models go in a separate dataset for each pipeline, such as `cms_medicare_ncd_dbt_dev`. Terraform creates
the datasets; dbt stops if one is missing. Prod is built only by the scheduled workflows, after the load.

## Exporting the marts

Two pipelines send a finished mart somewhere else. Build the dbt models first, then:

```sh
uv run python -m pipelines.hugging_face.export               # repo_summary to a CSV file in the bucket
uv run python -m pipelines.clinicaltrials_gov.export         # changed trials to Postgres in Supabase
uv run python -m pipelines.clinicaltrials_gov.export --full  # replace the whole table
```

- **Hugging Face** replaces `hugging_face/<env>/export/repo_summary/latest.csv` on each run.
- **ClinicalTrials.gov** writes to the `clinicaltrials_gov_dev` schema, or `clinicaltrials_gov` in prod. Only
  `--full` removes trials that are gone from the source. Run it after a `--full` load and `--full-refresh` build.
- **Cost:** each export runs one BigQuery query, which is refused if it would scan over 1 GiB. The trials
  export fails if the Supabase database passes 400 MB, because the free plan stops at 500 MB.

### Setting up Supabase

Create a project on the free plan, then run this in its SQL editor with a long random password. The login can
create and own its own schemas, so the export never needs the admin login.

```sql
create role pipeline_exporter with login password 'replace-me';
grant create on database postgres to pipeline_exporter;
grant pipeline_exporter to postgres;  -- lets you see the exported tables in the dashboard
```

Copy the **session pooler** connection string from the project's Connect panel (GitHub can't reach the direct
one). Replace the user `postgres.<project>` with `pipeline_exporter.<project>`, and fill in the password.
Save it as `SUPABASE_DB_URL` in `.env`, and as a GitHub Actions secret for prod. Don't add the exported
schemas to the project's exposed API schemas.

## Exploring data

Notebooks live in `notebooks/<pipeline>/`. In Claude Code, run `/bigquery-notebook` to start a marimo
notebook connected to BigQuery and work on it together.
