---
name: bigquery-notebook
description: Start a marimo notebook connected to this project's BigQuery data and pair on it. Use when the user wants to explore, query or chart pipeline data in a notebook, or to start a marimo pair session in this repo.
---

# BigQuery notebook

Creates or opens a notebook in `notebooks/`, then hands over to `marimo-pair:marimo-pair` for the live work.
Run every command from the repo root.

## 1. Pick the notebook

- Folders are project areas, named after pipelines: `cms_medicare_ncd`, `clinicaltrials_gov`, `hugging_face`.
  Pick the one that matches the request, and ask only if it's unclear.
- Reopen an existing notebook if the user is continuing earlier work. Otherwise copy the template, with a
  short snake_case topic as the name. `-n` stops it from overwriting an existing file:

```sh
cp -n .agents/skills/bigquery-notebook/template.py notebooks/<area>/<topic>.py
```

The template takes its dataset from the folder name, so it needs no edits. It logs in as the agent service
account, reads the area's dev dataset, and gives you `run_query(sql)`, which returns a pandas DataFrame.

That dataset holds the source tables (`src__`) and the dbt models (`stg__`, `mrt__`). Prefer the `mrt__` tables,
which are cleaned and tested, when one covers the question.

`clinicaltrials_gov` and `hugging_face` haven't moved to this layout yet, so the template won't find their data.
Name the old datasets in the query instead, such as `hugging_face_dev.models` or `hugging_face_dbt_dev.repos`.

For a new area, create the folder with the pipeline's exact name.

## 2. Start marimo

Invoke the `marimo-pair:marimo-pair` skill and check for a running server first. If this notebook isn't
open, start it in the background:

```sh
uv run marimo edit notebooks/<area>/<topic>.py --no-token
```

It opens in the browser, which has to stay open for pairing to work. Don't add `--headless` or `--sandbox`.

## 3. Pair

Follow `marimo-pair:marimo-pair` from here, and make every notebook change through it. To answer a specific
data question end to end, use the `marimo-data-analysis` skill if it's available, with this notebook's
`run_query` as the connection.

## Rules

- **Read only.** Query through `run_query`, which refuses anything but `SELECT`. The service account itself
  can write, so don't use `client` directly.
- **Save quota.** All queries in the project share about 30 GiB a day, scheduled runs included. Select only the
  columns you need. `LIMIT` usually doesn't reduce the scan. `run_query` prints the size of each scan and stops
  at 5 GiB.
- **Use dev.** Change `env="dev"` to `"prd"` only if the user asks for prd data.
- **Commit code only.** Outputs, exports and data files are ignored by git. The repo is public, so keep project
  IDs, bucket names and emails out of cells.
- **Packages:** use `uv add --dev <package>`, not marimo's installer, then restart the notebook.

If login fails, check that `.env` is filled in and ask the user to run
`gcloud auth application-default login`. In a Claude Code cloud session, check the environment's network
secret instead. Don't work around a permission error.
