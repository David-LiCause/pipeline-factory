"""Sepsis trials from the ClinicalTrials.gov API, merged into BigQuery by trial ID.

Each run asks only for trials updated since the last one.
"""

from __future__ import annotations

from dlt.extract import DltSource
from dlt.sources.rest_api import rest_api_source

from shared.ingest import runner
from shared.settings import Run

NAME = "clinicaltrials_gov"
CONDITION = "sepsis"
FIRST_DATE = "1999-01-01"  # before the registry opened, so the first run loads every trial
OVERLAP_DAYS = 7  # re-read this many days on each run, so late changes aren't missed
PAGE_SIZE = 500

# A run with no changes loads no trials, so there's no minimum.
MIN_ROWS = {"src__studies": 0}

# The API's lists sit three levels down, so a lower limit would create no child tables. Objects
# nested deeper than this stay as JSON. dlt starts counting again inside each child table.
MAX_NESTING = 3


def add_key_and_cursor(study: dict) -> dict:
    """Copy the trial ID and last update date to the top level, where dlt can use them."""
    protocol = study["protocolSection"]
    study["nct_id"] = protocol["identificationModule"]["nctId"]
    study["last_update_post_date"] = protocol["statusModule"]["lastUpdatePostDateStruct"]["date"]
    return study


def trials() -> DltSource:
    return rest_api_source(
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
                    "write_disposition": "merge",
                    "max_table_nesting": MAX_NESTING,
                    # Reported results alone would add about 28 tables, so keep them in one column.
                    "columns": {"resultsSection": {"data_type": "json"}},
                    "processing_steps": [{"map": add_key_and_cursor}],
                    "endpoint": {
                        "path": "studies",
                        "data_selector": "studies",
                        "params": {
                            "query.cond": CONDITION,
                            "filter.advanced": (
                                "AREA[LastUpdatePostDate]RANGE[{incremental.start_value},MAX]"
                            ),
                            "pageSize": PAGE_SIZE,
                        },
                        "incremental": {
                            "cursor_path": "last_update_post_date",
                            "initial_value": FIRST_DATE,
                            "lag": OVERLAP_DAYS,
                        },
                    },
                }
            ],
        },
        name=NAME,
    )


def run(run: Run) -> None:
    pipeline = runner.build_pipeline(run, via_gcs=False, merges=True)
    runner.load(pipeline, trials(), run, min_rows=MIN_ROWS)
