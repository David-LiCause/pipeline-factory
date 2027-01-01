"""Loads a dlt source into the src__ tables of a pipeline's dataset."""

from __future__ import annotations

from collections.abc import Mapping

import dlt
from dlt.common.pipeline import LoadInfo
from dlt.extract import DltResource
from dlt.extract.source import DltSource

from shared import checks
from shared.clients import bigquery, google
from shared.settings import LOCAL_DIR, Run, setting

PREFIX = "src__"

# Accept new tables and columns, but stop if a column's type changes. By default, dlt puts the new
# values in a second column and leaves the original one empty, with no error.
SCHEMA_CONTRACT = {"tables": "evolve", "columns": "evolve", "data_type": "freeze"}


def build_pipeline(run: Run, *, via_gcs: bool, merges: bool = False) -> dlt.Pipeline:
    """A dlt pipeline that writes to this run's dataset. Set merges if any table is merged."""
    if run.limit:
        # A partial load would replace good tables and move the saved cursor, so keep it local.
        LOCAL_DIR.mkdir(exist_ok=True)
        database = LOCAL_DIR / f"{run.name}.duckdb"
        database.unlink(missing_ok=True)
        return dlt.pipeline(
            run.pipeline_name,
            destination=dlt.destinations.duckdb(
                str(database), enable_dataset_name_normalization=False
            ),
            dataset_name=run.dataset,
        ).drop()

    bigquery.ensure_datasets(run, merges=merges)
    credentials = google.google_credentials()
    staging = None
    if via_gcs:
        staging = dlt.destinations.filesystem(
            run.bucket_url("ingest/src"),
            credentials=google.dlt_credentials(credentials),
            # Without this, dlt reads and writes the bucket as you, not as the service account.
            kwargs=google.gcs_options(credentials),
            enable_dataset_name_normalization=False,
        )
    pipeline = dlt.pipeline(
        run.pipeline_name,
        destination=dlt.destinations.bigquery(
            credentials=google.dlt_credentials(credentials),
            project_id=setting("GCP_PROJECT_ID"),
            # By default dlt turns the two underscores in <pipeline>__dev into one.
            enable_dataset_name_normalization=False,
        ),
        staging=staging,
        dataset_name=run.dataset,
    )
    # Always start from the state saved in BigQuery, as a clean machine would. Then a failed run
    # can't leave behind a cursor that has moved past rows that were never loaded.
    pipeline = pipeline.drop()
    pipeline.sync_destination()
    return pipeline


def add_prefix(resource: DltResource) -> None:
    name = resource.table_name
    if callable(name):  # a resource that picks the table for each row
        resource.apply_hints(table_name=lambda row: f"{PREFIX}{name(row)}")
    else:
        resource.apply_hints(table_name=f"{PREFIX}{name}")


def load(
    pipeline: dlt.Pipeline, source: DltSource, run: Run, *, min_rows: Mapping[str, int]
) -> LoadInfo:
    """Run the load and print how many rows went into each table.

    `min_rows` has the fewest rows each src__ table may get. It's checked before anything reaches
    the destination, so a short load keeps the old tables, even with --full.
    """
    for resource in source.resources.values():
        add_prefix(resource)
    if run.limit:
        source.add_limit(run.limit)
    # The three parts of pipeline.run(), with the row check before the last one.
    pipeline.extract(
        source,
        refresh="drop_sources" if run.full else None,
        schema_contract=SCHEMA_CONTRACT,
    )
    counts = pipeline.normalize().row_counts
    if not run.limit:
        checks.check_min_rows(counts, min_rows)
    info = pipeline.load()
    info.raise_on_failed_jobs()
    for table, rows in sorted(counts.items()):
        if not table.startswith("_dlt"):
            print(f"  {table}: {rows:,} rows", flush=True)
    return info
