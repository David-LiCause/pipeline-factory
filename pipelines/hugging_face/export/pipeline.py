"""The repo_summary mart as one CSV file in GCS, replacing the last one on each run."""

from __future__ import annotations

from collections.abc import Iterator

import dlt

from shared.export import marts, runner
from shared.settings import Run

NAME = "hugging_face"

# Set here so the file always has the same columns, in the same order.
COLUMNS = {
    "repo_summary_key": {"data_type": "text"},
    "repo_type": {"data_type": "text"},
    "task": {"data_type": "text"},
    "repo_count": {"data_type": "bigint"},
    "downloads_30d": {"data_type": "bigint"},
    "likes": {"data_type": "bigint"},
}
MAX_ROWS = 100_000  # a normal summary has about 115


def query(run: Run) -> str:
    # One row over the limit is enough to know there are too many.
    return (
        f"select {', '.join(COLUMNS)} from `{run.dataset}.mrt__repo_summary` limit {MAX_ROWS + 1}"
    )


@dlt.resource(name="repo_summary", write_disposition="replace", file_format="csv", columns=COLUMNS)
def repo_summary(run: Run) -> Iterator[list[dict]]:
    rows = list(marts.read_mart(query(run)))
    # Raising here stops the run before anything is written, so the last file stays.
    if not rows:
        raise RuntimeError("mrt__repo_summary is empty, so nothing was exported.")
    if len(rows) > MAX_ROWS:
        raise RuntimeError(f"repo_summary has over {MAX_ROWS:,} rows, so something is wrong")
    yield rows


def run(run: Run) -> None:
    # Every run replaces the whole file, so --full makes no difference here.
    runner.export(runner.csv_pipeline(run), repo_summary(run))
