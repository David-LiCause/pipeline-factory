"""The repo_summary mart as one CSV file in GCS, replacing the last one on each run."""

from __future__ import annotations

from collections.abc import Iterator

import dlt

from pipelines import common, exports
from pipelines.hugging_face.pipeline import NAME

# Set here so the file always has the same columns, in the same order.
COLUMNS = {
    "repo_summary_key": {"data_type": "text"},
    "repo_type": {"data_type": "text"},
    "task": {"data_type": "text"},
    "repo_count": {"data_type": "bigint"},
    "downloads": {"data_type": "bigint"},
    "likes": {"data_type": "bigint"},
}
MAX_ROWS = 100_000  # a normal summary has about 100


def query(run: common.Run) -> str:
    # One row over the limit is enough to know there are too many.
    return f"select {', '.join(COLUMNS)} from `{run.marts}.repo_summary` limit {MAX_ROWS + 1}"


@dlt.resource(name="repo_summary", write_disposition="replace", file_format="csv", columns=COLUMNS)
def repo_summary(run: common.Run) -> Iterator[list[dict]]:
    rows = list(exports.read_mart(query(run)))
    # Raising here stops the run before anything is written, so the last file stays.
    if not rows:
        raise RuntimeError("The repo_summary mart is empty. Build it with dbt before exporting.")
    if len(rows) > MAX_ROWS:
        raise RuntimeError(f"repo_summary has over {MAX_ROWS:,} rows, so something is wrong")
    yield rows


def run(run: common.Run) -> None:
    # Every run replaces the whole file, so --full makes no difference here.
    exports.export(exports.csv_pipeline(run), repo_summary(run))


if __name__ == "__main__":
    common.main(NAME, run, export=True)
