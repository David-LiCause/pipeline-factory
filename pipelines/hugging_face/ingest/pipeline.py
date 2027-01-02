"""Every public model, dataset and Space on Hugging Face, and what each Space uses.

hub-stats Parquet files -> latest originals kept in Cloud Storage -> BigQuery
older hub-stats copies -> only the numbers that change -> BigQuery history
Spaces API -> the models and datasets each Space uses -> BigQuery
"""

from __future__ import annotations

import os
import re
import tempfile
import time
from collections.abc import Iterator
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime
from pathlib import Path
from typing import BinaryIO

import dlt
import fsspec
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq
from dlt.common import json
from dlt.extract import DltResource
from dlt.sources.helpers import requests

from shared.ingest import downloads, raw_files, runner
from shared.settings import Run

NAME = "hugging_face"
HUB = "https://huggingface.co"
API = f"{HUB}/api"
REPO = "cfahlgren1/hub-stats"  # a public copy of the whole catalog, updated daily

# hub-stats has one file for each type of asset.
FILES = {"model": "models.parquet", "dataset": "datasets.parquet", "space": "spaces.parquet"}
PAGES = {"model": f"{HUB}/", "dataset": f"{HUB}/datasets/", "space": f"{HUB}/spaces/"}

HISTORY_START = date(2024, 10, 1)
# The numbers that change, and their types. Older copies don't have all of them.
NUMBERS = {
    "downloads": pa.int64(),
    "downloadsAllTime": pa.int64(),
    "likes": pa.int64(),
    "trendingScore": pa.float64(),
}
LINK_SCHEMA = pa.schema(
    [(column, pa.string()) for column in ("_id", "space_id", "asset_type", "asset_id")]
)
BATCH_ROWS = 50_000
PAGE_SIZE = 1000  # the most the API gives
SPARE_REQUESTS = 10  # wait for the next window when the API says this few are left

# The load stops before replacing anything if a table has fewer rows than this.
MIN_ROWS = {
    "src__models": 3_000_000,
    "src__datasets": 1_100_000,
    "src__spaces": 1_400_000,
    "src__space_links": 1,
    "src__engagement_history": 0,  # only loads copies it doesn't have yet
}


@dataclass(frozen=True)
class Copy:
    """One version of a hub-stats file: the commit that wrote it, and when."""

    commit: str
    day: date


Downloads = dict[tuple[str, Copy], Path]  # the files on this machine, by type of asset and copy


def headers(url: str) -> dict[str, str]:
    """A token is optional. It only raises the API's rate limit, and only Hugging Face gets it."""
    token = os.environ.get("HF_TOKEN")
    return {"Authorization": f"Bearer {token}"} if token and url.startswith(f"{HUB}/") else {}


def wait_for_quota(response_headers) -> None:
    """The API says how many requests are left, and in how many seconds the count starts again."""
    left = re.search(r"r=(\d+);t=(\d+)", response_headers.get("ratelimit", ""))
    if left and int(left[1]) < SPARE_REQUESTS:
        time.sleep(int(left[2]) + 1)


def today() -> date:
    return datetime.now(UTC).date()


def copies_at(revision: str) -> dict[str, Copy]:
    """The version of each file that a commit has, keyed by type of asset."""
    url = f"{API}/datasets/{REPO}/paths-info/{revision}"
    response = requests.post(
        url,
        json={"paths": list(FILES.values()), "expand": True},
        headers=headers(url),
    )
    wait_for_quota(response.headers)
    commits = {info["path"]: info["lastCommit"] for info in response.json()}
    return {
        asset: Copy(commits[file]["id"], date.fromisoformat(commits[file]["date"][:10]))
        for asset, file in FILES.items()
        if file in commits
    }


def latest_copies() -> dict[str, Copy]:
    copies = copies_at("main")
    if missing := [file for asset, file in FILES.items() if asset not in copies]:
        raise ValueError(f"hub-stats has no {', '.join(missing)}")
    return copies


def list_commits() -> list[tuple[date, str]]:
    """Every hub-stats commit, oldest first."""
    url = f"{API}/datasets/{REPO}/commits/main?limit=1000"
    commits = []
    while url:
        response = requests.get(url, headers=headers(url))
        commits += [(date.fromisoformat(c["date"][:10]), c["id"]) for c in response.json()]
        url = response.links.get("next", {}).get("url")
        wait_for_quota(response.headers)
    return commits[::-1]


def quarters(until: date) -> Iterator[tuple[date, date]]:
    """The first day of each quarter since the history starts, and of the one after it."""
    start = HISTORY_START
    while start <= until:
        year, month = divmod(start.month + 2, 12)
        end = date(start.year + year, month + 1, 1)
        yield start, end
        start = end


def quarter_copies() -> Iterator[tuple[str, Copy]]:
    """The first version of each file in each quarter."""
    commits = list_commits()
    for start, end in quarters(today()):
        missing = set(FILES)
        for day, commit in commits:
            if not missing:
                break
            if start <= day < end:
                for asset, copy in copies_at(commit).items():
                    # Older than the quarter means this commit still has last quarter's file.
                    if asset in missing and copy.day >= start:
                        missing.remove(asset)
                        yield asset, copy
        if missing and end <= today():
            print(f"  Warning: hub-stats has no copy of {sorted(missing)} from the quarter {start}")


def file_url(asset: str, copy: Copy) -> str:
    return f"{HUB}/datasets/{REPO}/resolve/{copy.commit}/{FILES[asset]}"


def download(url: str, path: Path) -> None:
    with requests.get(url, headers=headers(url), stream=True) as response, path.open("wb") as file:
        downloads.save(response, file, url)


def open_remote(url: str) -> BinaryIO:
    """Read a file where it is, fetching only the parts that are asked for."""
    # trust_env: unlike most clients, aiohttp ignores HTTPS_PROXY unless told to use it.
    return fsspec.filesystem("http", client_kwargs={"trust_env": True}).open(url)


def open_copy(asset: str, copy: Copy, files: Downloads) -> pq.ParquetFile:
    """The downloaded file if this is the latest copy, and otherwise the one on Hugging Face."""
    path = files.get((asset, copy))
    return pq.ParquetFile(path or open_remote(file_url(asset, copy)), pre_buffer=True)


def nested_as_json(table: pa.Table) -> pa.Table:
    """Lists and structs become JSON text. BigQuery can't load them from Parquet as JSON."""
    for index, field in enumerate(table.schema):
        if pa.types.is_nested(field.type):
            values = table.column(index).to_pylist()
            text = [None if value is None else json.dumps(value) for value in values]
            table = table.set_column(index, field.name, pa.array(text, pa.string()))
    return table


def catalog(asset: str, copy: Copy, files: Downloads) -> Iterator[pa.Table]:
    """Every row and column of one file, with a link to each asset's page."""
    for batch in open_copy(asset, copy, files).iter_batches(BATCH_ROWS):
        table = nested_as_json(pa.Table.from_batches([batch]))
        # The parts to join must all be of one type, and hub-stats' text is large_string.
        page, separator = (pa.scalar(text, table["id"].type) for text in (PAGES[asset], ""))
        url = pc.binary_join_element_wise(page, table["id"], separator)
        yield table.append_column("url", url)


def history_rows(asset: str, copy: Copy, files: Downloads) -> pa.Table:
    """One row per asset in one copy, with only the numbers that change."""
    parquet = open_copy(asset, copy, files)
    columns = ["_id", "id", *(n for n in NUMBERS if n in parquet.schema_arrow.names)]
    found = parquet.read(columns=columns)
    rows = found.num_rows
    if not rows:
        raise ValueError(f"The {FILES[asset]} of {copy.day} has no rows")
    table = pa.table(
        {
            "asset_type": pa.repeat(asset, rows),
            # Older copies hold text as string and newer ones as large_string. One table needs one.
            "_id": found["_id"].cast(pa.string()),
            "id": found["id"].cast(pa.string()),
            "catalog_date": pa.repeat(pa.scalar(copy.day, pa.date32()), rows),
        }
        | {
            name: found[name].cast(kind) if name in columns else pa.nulls(rows, kind)
            for name, kind in NUMBERS.items()
        }
    )
    # hub-stats repeats a few assets, with different numbers. Keep the row with the highest ones.
    highest = ["downloadsAllTime", "likes", "downloads", "trendingScore"]
    table = table.sort_by([("_id", "ascending"), *((name, "descending") for name in highest)])
    ids = table["_id"].combine_chunks()
    first = pa.concat_arrays([pa.array([True]), pc.not_equal(ids[1:], ids[:-1])])
    table = table.filter(first)
    if repeated := rows - table.num_rows:
        print(f"  Warning: {FILES[asset]} of {copy.day} repeats {repeated:,} rows")
    # dlt wants the merge keys to be columns that are never empty.
    keys = ("asset_type", "catalog_date")
    return table.cast(pa.schema([f.with_nullable(f.name not in keys) for f in table.schema]))


@dlt.resource(
    name="engagement_history",
    # Replaces only the dates being loaded, so a copy is never added twice.
    write_disposition={"disposition": "merge", "strategy": "delete-insert"},
    merge_key=["asset_type", "catalog_date"],
)
def engagement_history(latest: dict[str, Copy], files: Downloads) -> Iterator[pa.Table]:
    # Saved only if the load succeeds.
    loaded = dlt.current.source_state().setdefault("history_dates", {})
    for asset, copy in [*quarter_copies(), *latest.items()]:
        days = loaded.setdefault(asset, [])
        if copy.day.isoformat() in days:
            continue
        table = history_rows(asset, copy, files)
        for batch in table.to_batches(BATCH_ROWS):
            yield pa.Table.from_batches([batch])
        days.append(copy.day.isoformat())


@dlt.resource(name="space_links", write_disposition="replace")
def space_links() -> Iterator[pa.Table]:
    url = f"{API}/spaces"
    # Oldest first pages by ID, so a Space can't move between pages during the run.
    params = {
        "limit": PAGE_SIZE,
        "sort": "createdAt",
        "direction": 1,
        "expand": ["models", "datasets"],
    }
    seen = 0
    while url:
        response = requests.get(url, params=params, headers=headers(url))
        spaces = response.json()
        seen += len(spaces)
        rows = [
            {"_id": space["_id"], "space_id": space["id"], "asset_type": kind, "asset_id": used}
            for space in spaces
            for kind in ("model", "dataset")
            for used in dict.fromkeys(space.get(f"{kind}s") or [])
        ]
        if rows:
            yield pa.Table.from_pylist(rows, schema=LINK_SCHEMA)
        url, params = response.links.get("next", {}).get("url"), None  # the link has them
        wait_for_quota(response.headers)
    print(f"  Asked the API about {seen:,} Spaces")


@dlt.source(name=NAME)
def source(latest: dict[str, Copy], files: Downloads) -> list[DltResource]:
    tables = [
        dlt.resource(catalog, name=f"{asset}s", write_disposition="replace")(asset, copy, files)
        for asset, copy in latest.items()
    ]
    return [*tables, space_links(), engagement_history(latest, files)]


def run(run: Run) -> None:
    pipeline = runner.build_pipeline(run, via_gcs=True, merges=True)
    latest = latest_copies()
    with tempfile.TemporaryDirectory() as folder:
        files: Downloads = {}
        if not run.limit:  # a limited run only reads the start of each file
            for asset, copy in latest.items():
                path = Path(folder) / FILES[asset]
                download(file_url(asset, copy), path)
                name = f"{asset}s_{copy.commit[:8]}.parquet"
                raw_files.save_raw(run, name, path.read_bytes())
                files[asset, copy] = path
        # Never full: dlt would drop the history. The other tables are reloaded on every run anyway.
        runner.load(pipeline, source(latest, files), replace(run, full=False), min_rows=MIN_ROWS)
