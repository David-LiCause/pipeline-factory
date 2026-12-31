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

Prod is loaded only by the scheduled GitHub Actions workflows on `main`.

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

## Exploring data

Notebooks live in `notebooks/<pipeline>/`. In Claude Code, run `/bigquery-notebook` to start a marimo
notebook connected to BigQuery and work on it together.
