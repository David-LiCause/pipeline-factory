# Names

`__` separates levels, and `_` separates words within a name.

## Pipelines

Each pipeline has one name, used everywhere: its folder, `NAME` in its code, its dbt project, its schedule, its bucket
folder and its datasets.

- **Format:** lowercase words joined by single underscores, such as `cms_medicare_ncd`. BigQuery datasets and Python
  packages don't allow hyphens.
- **Environments** are `dev` and `prd`, never `prod`.

## BigQuery

```
<project>/
  <pipeline>__<dev or prd>/
    src__<table>            source tables, loaded by dlt
    stg__<model>            dbt staging
    int__<model>            dbt intermediate, only if needed
    mrt__<model>            dbt marts
    snp__<model>            dbt snapshots, only if the pipeline keeps history
```

- **Source tables keep the source's own names** after `src__`, such as `src__ncd_trkg`. Readable names start at `stg__`.
- **Groups** are optional in any dbt layer, for pipelines with many models: `<layer>__<group>__<model>`, such as
  `mrt__eligibility__criteria`.
- **dbt model names are the table names.** They only need to be unique within a pipeline.
- **Lists inside a table** get their own table from dlt, also with `__`, such as `src__models__tags`.

## Cloud Storage

```
<bucket>/<pipeline>/<dev or prd>/
  ingest/
    raw/<load date>/                  original files, never edited
    src/<dataset>/src__<table>/       files dlt loads into BigQuery
  transform/<layer>/                  only for a step that creates files, such as parsing PDFs
    <model group>/                    optional, as in BigQuery
      <model>/                        files the step creates
  export/<export name>/               finished files
```

- **One bucket, with folders.** Never add a bucket for a pipeline.
- **`src/` doesn't always match its table.** If a pipeline only loads changes, the files hold the changes and the table
  holds everything.
- **dlt adds its own files and `_dlt` folders,** next to the table folders in `ingest/src/<dataset>/` and next to the
  finished files in `export/`. Leave them there.

## No Terraform change for a pipeline

Adding, changing or removing a pipeline must never need a Terraform change. Terraform sets up the project, bucket and
permissions once, and the owner applies it by hand, so each change would block pipeline work.

Pipeline code creates its own datasets, and nothing else in Google Cloud. `shared/clients/bigquery.py` sets their region
and the 30-day expiry for dev tables, so never create one another way.
