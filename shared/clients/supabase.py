"""The Supabase login, and a check that the free plan isn't filling up."""

from __future__ import annotations

import dlt
import psycopg2
from dlt.destinations.impl.postgres.configuration import PostgresCredentials

from shared.encryption import ssl_options

MAX_DATABASE_BYTES = 400 * 1024**2  # Supabase's free plan stops at 500 MB


def supabase_credentials(url: str) -> PostgresCredentials:
    """Check the login first. Errors here never include the connection string."""
    problem = None
    try:
        credentials = PostgresCredentials(url)
        # Encryption is optional by default, which could send the password in the clear.
        credentials.query = {
            "sslmode": "require",
            **(credentials.query or {}),
            **ssl_options(credentials.host),
        }
        psycopg2.connect(credentials.to_native_representation()).close()
    except Exception as error:
        problem = type(error).__name__
    if problem:
        raise SystemExit(f"Could not connect to Supabase ({problem}). Check SUPABASE_DB_URL.")
    return credentials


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
