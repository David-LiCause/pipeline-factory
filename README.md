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

## Exploring data

Notebooks live in `notebooks/<pipeline>/`. In Claude Code, run `/bigquery-notebook` to start a marimo
notebook connected to BigQuery and work on it together.
