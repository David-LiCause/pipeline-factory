"""Sepsis trials from the trials mart to Postgres in Supabase, updated by trial ID.

Each run sends only the trials dlt has loaded since the last export.
"""

from __future__ import annotations

from collections.abc import Iterator

import dlt

from pipelines import common, exports
from pipelines.clinicaltrials_gov.pipeline import NAME

# Set here so that a column with no values yet still exists.
COLUMNS = {
    "nct_id": {"data_type": "text"},
    "title": {"data_type": "text"},
    "overall_status": {"data_type": "text"},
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
    "dlt_load_id": {"data_type": "text"},
}
START = "0"  # sorts before every load ID


def query(run: common.Run) -> str:
    return (
        f"select {', '.join(COLUMNS)} from `{run.marts}.trials` where dlt_load_id > @last_load_id"
    )


@dlt.resource(name="trials", primary_key="nct_id", columns=COLUMNS)
def changed_trials(run: common.Run) -> Iterator[list[dict]]:
    # Saved in Supabase in the same load as the rows, so it only moves once they have arrived.
    state = dlt.current.resource_state()
    last = START if run.full else state.get("last_load_id", START)
    rows = list(exports.read_mart(query(run), last_load_id=last))
    if rows:
        state["last_load_id"] = max(row["dlt_load_id"] for row in rows)
        yield rows
    elif last == START:
        # Stop here, before anything is written, so an empty mart can't clear the table.
        raise RuntimeError("The trials mart is empty. Build it with dbt before exporting.")


def run(run: common.Run) -> None:
    pipeline = exports.postgres_pipeline(run)
    # A full export also removes trials that are no longer in the mart.
    how = "replace" if run.full else {"disposition": "merge", "strategy": "upsert"}
    exports.export(pipeline, changed_trials(run), write_disposition=how)
    exports.check_database_size(pipeline)


if __name__ == "__main__":
    common.main(NAME, run, export=True)
