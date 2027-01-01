"""The parts both exports need: reading a mart cheaply, and dlt pipelines that write elsewhere."""

from __future__ import annotations

from collections.abc import Iterator

import dlt
import psycopg2
from dlt.common.pipeline import LoadInfo
from dlt.destinations.impl.postgres.configuration import PostgresCredentials
from dlt.extract import DltResource
from google.cloud import bigquery

from pipelines import common

LOCATION = "us-central1"
MAX_BYTES_BILLED = 1024**3  # 1 GiB. BigQuery refuses a larger query and doesn't charge for it.
MAX_DATABASE_BYTES = 400 * 1024**2  # Supabase's free plan stops at 500 MB


def bigquery_client() -> bigquery.Client:
    return bigquery.Client(
        project=common.setting("GCP_PROJECT_ID"),
        credentials=common.google_credentials(),
        location=LOCATION,
    )


def read_mart(sql: str, **params: str) -> Iterator[dict]:
    """Run one query, with a limit on what it can cost, and return its rows."""
    config = bigquery.QueryJobConfig(
        maximum_bytes_billed=MAX_BYTES_BILLED,
        query_parameters=[
            bigquery.ScalarQueryParameter(name, "STRING", value) for name, value in params.items()
        ],
    )
    # By default a failed query can be run again, and billed again. One export is one query.
    job = bigquery_client().query(sql, job_config=config, job_retry=None)
    # Reading rows this way is free. Converting to Arrow or pandas would use the paid Storage API.
    rows = job.result(job_retry=None)
    print(f"  BigQuery billed {(job.total_bytes_billed or 0) / 1024**2:.0f} MiB", flush=True)
    return (dict(row) for row in rows)


def restore(pipeline: dlt.Pipeline) -> dlt.Pipeline:
    """Start from the state saved at the destination, as a clean machine would."""
    pipeline = pipeline.drop()
    pipeline.sync_destination()
    return pipeline


def supabase_credentials(url: str) -> PostgresCredentials:
    """Check the login first. Errors here never include the connection string."""
    problem = None
    try:
        credentials = PostgresCredentials(url)
        # Encryption is optional by default, which could send the password in the clear.
        credentials.query = {"sslmode": "require", **(credentials.query or {})}
        psycopg2.connect(credentials.to_native_representation()).close()
    except Exception as error:
        problem = type(error).__name__
    if problem:
        raise SystemExit(f"Could not connect to Supabase ({problem}). Check SUPABASE_DB_URL.")
    return credentials


def postgres_pipeline(run: common.Run) -> dlt.Pipeline:
    destination = dlt.destinations.postgres(
        supabase_credentials(common.setting("SUPABASE_DB_URL")),
        # Swap a replaced table's rows in one transaction, so readers never see it empty.
        replace_strategy="insert-from-staging",
    )
    return restore(dlt.pipeline(run.export_name, destination=destination, dataset_name=run.dataset))


def csv_pipeline(run: common.Run) -> dlt.Pipeline:
    """Writes each table to <pipeline>/<env>/export/<table>/latest.csv in the bucket."""
    # Applies to this process only, so the files staged by loads stay compressed.
    dlt.config["normalize.data_writer.disable_compression"] = True
    credentials = common.google_credentials()
    destination = dlt.destinations.filesystem(
        run.bucket_url("").rstrip("/"),
        credentials=common.dlt_credentials(credentials),
        kwargs=common.gcs_options(credentials),  # as in common.build_pipeline
        layout="{table_name}/latest.{ext}",
    )
    return restore(dlt.pipeline(run.export_name, destination=destination, dataset_name="export"))


def export(pipeline: dlt.Pipeline, resource: DltResource, **options) -> LoadInfo:
    info = pipeline.run(resource, **options)
    info.raise_on_failed_jobs()
    counts = pipeline.last_trace.last_normalize_info.row_counts if info.loads_ids else {}
    print(f"  {resource.name}: {counts.get(resource.name, 0):,} rows sent", flush=True)
    return info


def database_bytes(pipeline: dlt.Pipeline) -> int:
    with pipeline.sql_client() as client:
        return client.execute_sql("select pg_database_size(current_database())")[0][0]


def check_database_size(pipeline: dlt.Pipeline) -> None:
    """Fail well before the free plan's limit, while there is still room to fix it."""
    size = database_bytes(pipeline)
    print(f"  Supabase database: {size / 1024**2:.0f} MB used", flush=True)
    if size > MAX_DATABASE_BYTES:
        raise RuntimeError(
            f"Supabase is using {size / 1024**2:.0f} MB, over the "
            f"{MAX_DATABASE_BYTES / 1024**2:.0f} MB limit set for the free plan"
        )
