"""Medicare National Coverage Determinations, from the Medicare Coverage Database download.

ZIP download -> original kept in Cloud Storage -> CSVs parsed -> BigQuery.
"""

from __future__ import annotations

import csv
import hashlib
import io
from collections.abc import Iterator
from datetime import UTC, date, datetime

import dlt
from dlt.extract import DltResource
from dlt.sources.helpers import requests

from shared.ingest import downloads, raw_files, runner
from shared.settings import Run

NAME = "cms_medicare_ncd"
URL = "https://downloads.cms.gov/medicare-coverage-database/downloads/exports/ncd.zip"

# Each table is one CSV of the same name. The key is the set of columns that identify a row.
KEYS = {
    "ncd_trkg": ["NCD_id", "NCD_vrsn_num"],
    "ncd_trkg_bnft_xref": ["NCD_id", "NCD_vrsn_num", "bnft_ctgry_cd"],
    "ncd_bnft_ctgry_ref": ["bnft_ctgry_cd"],
    "ncd_pblctn_ref": ["pblctn_cd"],
}

# The load stops before replacing anything if a table has fewer rows than this.
MIN_ROWS = {
    "src__ncd_trkg": 300,
    "src__ncd_trkg_bnft_xref": 1,
    "src__ncd_bnft_ctgry_ref": 1,
    "src__ncd_pblctn_ref": 1,
}

# The most to download, and to unpack from each ZIP. It's below the shared default because memory
# holds the ZIPs, the CSVs and their rows all at once. The download was 1.3 MB in January 2027.
MAX_BYTES = 1 * downloads.GIB

QUIET_DAYS = 90  # warn if CMS hasn't updated any policy for longer than this

# Some policy texts are longer than Python's default limit for one CSV field.
csv.field_size_limit(10_000_000)


def read_csvs(download: bytes) -> dict[str, str]:
    """Get the CSVs out of the ZIP inside the downloaded ZIP, keyed by table name."""
    inner = downloads.unzip(download, "ncd.zip", "ncd_csv.zip", MAX_BYTES)["ncd_csv.zip"]
    csvs = {
        name.removesuffix(".csv"): content.decode("utf-8-sig")
        for name, content in downloads.unzip(inner, "ncd_csv.zip", "*.csv", MAX_BYTES).items()
    }
    if missing := sorted(KEYS.keys() - csvs.keys()):
        raise ValueError(f"The download is missing {missing}. It has {sorted(csvs)}")
    if new := sorted(csvs.keys() - KEYS.keys()):
        print(f"  Warning: the download has new CSVs, which weren't loaded: {new}")
    return {name: csvs[name] for name in KEYS}


def content_hash(csvs: dict[str, str]) -> str:
    """Identify the data itself. The ZIP's own date changes even when the CSVs don't."""
    digest = hashlib.sha256()
    for name in sorted(csvs):
        digest.update(f"{name}\0{csvs[name]}\0".encode())
    return digest.hexdigest()


def last_updated(policies: str) -> datetime:
    """When CMS last changed a policy: the later of two timestamps, as its dictionary says."""
    rows = csv.DictReader(io.StringIO(policies, newline=""))
    return max(
        datetime.fromisoformat(row[column])
        for row in rows
        for column in ("last_updt_tmstmp", "last_clrnc_tmstmp")
        if row[column]
    )


def today() -> date:
    return datetime.now(UTC).date()


def warn_if_quiet(policies: str) -> None:
    """Unchanged data is normal, so a download that has stopped updating only gets a warning."""
    updated = last_updated(policies).date()
    if (today() - updated).days > QUIET_DAYS:
        print(f"  Warning: CMS last updated a policy on {updated}, over {QUIET_DAYS} days ago.")


def table(name: str, text: str, data_hash: str) -> DltResource:
    reader = csv.DictReader(io.StringIO(text, newline=""))

    def rows() -> Iterator[list[dict]]:
        # Saved only if the load succeeds.
        dlt.current.source_state()["content_hash"] = data_hash
        yield list(reader)

    return dlt.resource(
        rows,
        name=name,
        primary_key=KEYS[name],
        write_disposition="replace",
        # Load everything as text. Types are set in dbt.
        columns={column: {"data_type": "text"} for column in reader.fieldnames or []},
    )


@dlt.source(name=NAME)
def coverage_determinations(csvs: dict[str, str]) -> list[DltResource]:
    data_hash = content_hash(csvs)
    return [table(name, text, data_hash) for name, text in csvs.items()]


def saved_hash(pipeline: dlt.Pipeline) -> str | None:
    return pipeline.state.get("sources", {}).get(NAME, {}).get("content_hash")


def download() -> bytes:
    content = io.BytesIO()
    with requests.get(URL, stream=True) as response:
        downloads.save(response, content, URL, MAX_BYTES)
    return content.getvalue()


def run(run: Run) -> None:
    pipeline = runner.build_pipeline(run, via_gcs=True)
    content = download()
    csvs = read_csvs(content)
    data_hash = content_hash(csvs)
    if not run.full and saved_hash(pipeline) == data_hash:
        print("  The CSVs haven't changed since the last load. Nothing to do.")
        warn_if_quiet(csvs["ncd_trkg"])
        return
    raw_files.save_raw(run, f"ncd_{data_hash[:8]}.zip", content)
    runner.load(pipeline, coverage_determinations(csvs), run, min_rows=MIN_ROWS)
