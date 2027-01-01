"""Reads a finished mart from BigQuery, with a limit on what it can cost."""

from __future__ import annotations

from collections.abc import Iterator

from google.cloud.bigquery import QueryJobConfig, ScalarQueryParameter

from shared.clients import bigquery

MAX_BYTES_BILLED = 1024**3  # 1 GiB. BigQuery refuses a larger query and doesn't charge for it.


def read_mart(sql: str, **params: str) -> Iterator[dict]:
    """Run one query and return its rows. Pass values as parameters, written @name in the SQL."""
    config = QueryJobConfig(
        maximum_bytes_billed=MAX_BYTES_BILLED,
        query_parameters=[
            ScalarQueryParameter(name, "STRING", value) for name, value in params.items()
        ],
    )
    # By default a failed query can be run again, and billed again. One export is one query.
    job = bigquery.client().query(sql, job_config=config, job_retry=None)
    # Reading rows this way is free. Converting to Arrow or pandas would use the paid Storage API.
    rows = job.result(job_retry=None)
    print(f"  BigQuery billed {(job.total_bytes_billed or 0) / 1024**2:.0f} MiB", flush=True)
    return (dict(row) for row in rows)
