"""Sepsis trials from the ClinicalTrials.gov API, as a full copy on each run.

API pages -> JSON files in GCS -> BigQuery, replacing the last copy.
"""

from __future__ import annotations

from dlt.extract import DltSource
from dlt.sources.rest_api import rest_api_source

from shared.ingest import runner
from shared.settings import Run

NAME = "clinicaltrials_gov"
CONDITION = "sepsis"
PAGE_SIZE = 500

# About 90% of normal. With fewer trials, the load stops before replacing anything.
MIN_ROWS = {"src__studies": 3_500}

# The API's lists sit three levels down, so a lower limit would create no child tables. Objects
# nested deeper than this stay as JSON. dlt starts counting again inside each child table.
MAX_NESTING = 3


def add_key_and_date(study: dict) -> dict:
    """Copy the trial ID and last update date to the top level, where they're easy to use."""
    protocol = study["protocolSection"]
    study["nct_id"] = protocol["identificationModule"]["nctId"]
    study["last_update_post_date"] = protocol["statusModule"]["lastUpdatePostDateStruct"]["date"]
    return study


def trials() -> DltSource:
    source = rest_api_source(
        {
            "client": {
                "base_url": "https://clinicaltrials.gov/api/v2/",
                "paginator": {
                    "type": "cursor",
                    "cursor_path": "nextPageToken",
                    "cursor_param": "pageToken",
                },
            },
            "resources": [
                {
                    "name": "studies",
                    "primary_key": "nct_id",
                    "write_disposition": "replace",
                    "max_table_nesting": MAX_NESTING,
                    # Reported results alone would add about 28 tables, so keep them in one column.
                    "columns": {"resultsSection": {"data_type": "json"}},
                    "processing_steps": [{"map": add_key_and_date}],
                    "endpoint": {
                        "path": "studies",
                        "data_selector": "studies",
                        "params": {"query.cond": CONDITION, "pageSize": PAGE_SIZE},
                    },
                }
            ],
        },
        name=NAME,
    )
    # The bucket's default, Parquet, can't load JSON columns into BigQuery.
    source.resources["studies"].apply_hints(file_format="jsonl")
    return source


def run(run: Run) -> None:
    pipeline = runner.build_pipeline(run, via_gcs=True)
    runner.load(pipeline, trials(), run, min_rows=MIN_ROWS)
