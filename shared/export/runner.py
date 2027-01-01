"""dlt pipelines that send a finished mart to Supabase or to a CSV file in the bucket."""

from __future__ import annotations

import dlt
from dlt.common.pipeline import LoadInfo
from dlt.extract import DltResource

from shared.clients import google, supabase
from shared.settings import Run, setting


def restore(pipeline: dlt.Pipeline) -> dlt.Pipeline:
    """Start from the state saved at the destination, as a clean machine would."""
    pipeline = pipeline.drop()
    pipeline.sync_destination()
    return pipeline


def postgres_pipeline(run: Run) -> dlt.Pipeline:
    """Writes to the schema <pipeline>__<env> in Supabase."""
    destination = dlt.destinations.postgres(
        supabase.supabase_credentials(setting("SUPABASE_DB_URL")),
        # Swap a replaced table's rows in one transaction, so readers never see it empty.
        replace_strategy="insert-from-staging",
        # By default dlt turns the two underscores in <pipeline>__dev into one.
        enable_dataset_name_normalization=False,
    )
    return restore(dlt.pipeline(run.export_name, destination=destination, dataset_name=run.dataset))


def csv_pipeline(run: Run) -> dlt.Pipeline:
    """Writes each table to <pipeline>/<env>/export/<table>/latest.csv in the bucket."""
    # Applies to this process only. The export is the last step, so the files that the load put in
    # the bucket were already compressed.
    dlt.config["normalize.data_writer.disable_compression"] = True
    credentials = google.google_credentials()
    destination = dlt.destinations.filesystem(
        run.bucket_url(""),
        credentials=google.dlt_credentials(credentials),
        # Without this, dlt reads and writes the bucket as you, not as the service account.
        kwargs=google.gcs_options(credentials),
        layout="{table_name}/latest.{ext}",
        enable_dataset_name_normalization=False,
    )
    return restore(dlt.pipeline(run.export_name, destination=destination, dataset_name="export"))


def export(pipeline: dlt.Pipeline, resource: DltResource, **options) -> LoadInfo:
    """Send one table and print how many rows went."""
    info = pipeline.run(resource, **options)
    info.raise_on_failed_jobs()
    counts = pipeline.last_trace.last_normalize_info.row_counts if info.loads_ids else {}
    print(f"  {resource.name}: {counts.get(resource.name, 0):,} rows sent", flush=True)
    return info
