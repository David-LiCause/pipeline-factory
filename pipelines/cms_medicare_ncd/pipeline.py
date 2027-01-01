"""Medicare National Coverage Determinations, from the Medicare Coverage Database download.

ZIP download -> original kept in GCS -> CSVs parsed -> Parquet in GCS -> BigQuery.
"""

from __future__ import annotations

import csv
import hashlib
import io
import zipfile
from collections.abc import Iterator
from datetime import UTC, datetime

import dlt
import gcsfs
from dlt.extract import DltResource
from dlt.sources.helpers import requests

from pipelines import common

NAME = "cms_medicare_ncd"
URL = "https://downloads.cms.gov/medicare-coverage-database/downloads/exports/ncd.zip"

# Each table is one CSV of the same name. The key is the set of columns that identify a row.
KEYS = {
    "ncd_trkg": ["NCD_id", "NCD_vrsn_num"],
    "ncd_trkg_bnft_xref": ["NCD_id", "NCD_vrsn_num", "bnft_ctgry_cd"],
    "ncd_bnft_ctgry_ref": ["bnft_ctgry_cd"],
    "ncd_pblctn_ref": ["pblctn_cd"],
}

# Some policy texts are longer than Python's default limit for one CSV field.
csv.field_size_limit(10_000_000)


def read_csvs(download: bytes) -> dict[str, str]:
    """Get the CSVs out of the ZIP inside the downloaded ZIP, keyed by table name."""
    with zipfile.ZipFile(io.BytesIO(download)) as outer:
        inner_bytes = outer.read("ncd_csv.zip")
    with zipfile.ZipFile(io.BytesIO(inner_bytes)) as inner:
        csvs = {
            name.removesuffix(".csv"): inner.read(name).decode("utf-8-sig")
            for name in inner.namelist()
            if name.endswith(".csv")
        }
    if csvs.keys() != KEYS.keys():
        raise ValueError(f"Expected the CSVs {sorted(KEYS)}, found {sorted(csvs)}")
    return csvs


def content_hash(csvs: dict[str, str]) -> str:
    """Identify the data itself. The ZIP's own date changes even when the CSVs don't."""
    digest = hashlib.sha256()
    for name in sorted(csvs):
        digest.update(f"{name}\0{csvs[name]}\0".encode())
    return digest.hexdigest()


def table(name: str, text: str, data_hash: str) -> DltResource:
    reader = csv.DictReader(io.StringIO(text, newline=""))

    def rows() -> Iterator[list[dict]]:
        found = list(reader)
        if not found:
            raise ValueError(f"{name}.csv has no rows")
        # Saved only if the load succeeds.
        dlt.current.source_state()["content_hash"] = data_hash
        yield found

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
    return requests.get(URL).content


def save_original(run: common.Run, content: bytes, data_hash: str) -> None:
    """Keep the untouched ZIP, so the data can be parsed again without downloading it."""
    files = gcsfs.GCSFileSystem(**common.gcs_options(common.google_credentials()))
    name = f"ncd_{datetime.now(UTC):%Y-%m-%d}_{data_hash[:8]}.zip"
    files.pipe_file(f"{run.bucket_url('raw')}/{name}", content)


def run(run: common.Run) -> None:
    pipeline = common.build_pipeline(run, via_gcs=True)
    content = download()
    csvs = read_csvs(content)
    data_hash = content_hash(csvs)
    if not run.full and saved_hash(pipeline) == data_hash:
        print("  The CSVs haven't changed since the last load. Nothing to do.")
        return
    if not run.limit:
        save_original(run, content, data_hash)
    common.load(pipeline, coverage_determinations(csvs), run)
