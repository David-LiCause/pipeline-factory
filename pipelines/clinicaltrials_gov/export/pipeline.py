"""Sepsis trials from the trials mart to Supabase, replacing the whole table on each run."""

from __future__ import annotations

from collections.abc import Iterator

import dlt

from shared.clients import supabase
from shared.export import marts, runner
from shared.settings import Run

NAME = "clinicaltrials_gov"

# Set here so that a column with no values yet still exists.
COLUMNS = {
    "nct_id": {"data_type": "text"},
    "title": {"data_type": "text"},
    "mentions_sepsis": {"data_type": "bool"},
    "overall_status": {"data_type": "text"},
    "is_open": {"data_type": "bool"},
    "why_stopped": {"data_type": "text"},
    "study_type": {"data_type": "text"},
    "enrollment_count": {"data_type": "bigint"},
    "enrollment_type": {"data_type": "text"},
    "lead_sponsor": {"data_type": "text"},
    "lead_sponsor_class": {"data_type": "text"},
    "has_results": {"data_type": "bool"},
    "start_date": {"data_type": "date"},
    "primary_completion_date": {"data_type": "date"},
    "completion_date": {"data_type": "date"},
    "first_posted_date": {"data_type": "date"},
    "last_updated_at": {"data_type": "timestamp"},
}


def query(run: Run) -> str:
    return f"select {', '.join(COLUMNS)} from `{run.dataset}.mrt__trials`"


@dlt.resource(name="trials", primary_key="nct_id", write_disposition="replace", columns=COLUMNS)
def trials(run: Run) -> Iterator[list[dict]]:
    rows = list(marts.read_mart(query(run)))
    # Raising here stops the run before anything is written, so the last export stays.
    if not rows:
        raise RuntimeError("mrt__trials is empty, so nothing was exported.")
    yield rows


def run(run: Run) -> None:
    pipeline = runner.postgres_pipeline(run)
    runner.export(pipeline, trials(run))
    supabase.check_database_size(pipeline)
