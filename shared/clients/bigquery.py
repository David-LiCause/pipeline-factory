"""The BigQuery client, and the datasets each pipeline writes to."""

from __future__ import annotations

import warnings

from google.cloud import bigquery

from shared.clients import google
from shared.settings import DEV_EXPIRY_DAYS, REGION, Run, setting

# Only matters when reading large query results, which these pipelines don't do.
warnings.filterwarnings("ignore", message="Cannot create BigQuery Storage client")


def client() -> bigquery.Client:
    return bigquery.Client(
        project=setting("GCP_PROJECT_ID"), credentials=google.google_credentials(), location=REGION
    )


def ensure_datasets(run: Run, *, merges: bool = False) -> None:
    """Create this run's dataset if it's missing, and correct its settings if it isn't.

    Tables in dev expire, and tables in prd never do. Merging also needs dlt's own staging dataset.

    The dataset is made here, before dlt or dbt runs, because dlt can create one but can't set a
    default expiry on it. The tables from a first dev run would then never expire.
    """
    bq = client()
    expiry = DEV_EXPIRY_DAYS * 24 * 60 * 60 * 1000 if run.env == "dev" else None
    for name in [run.dataset, f"{run.dataset}_staging"] if merges else [run.dataset]:
        wanted = bigquery.Dataset(f"{bq.project}.{name}")
        wanted.location = REGION
        wanted.default_table_expiration_ms = expiry
        dataset = bq.create_dataset(wanted, exists_ok=True)
        if dataset.location != REGION:
            raise RuntimeError(f"The dataset {name} is in {dataset.location}, not {REGION}")
        if dataset.default_table_expiration_ms != expiry:
            dataset.default_table_expiration_ms = expiry
            bq.update_dataset(dataset, ["default_table_expiration_ms"])
