"""Active models, datasets and Spaces on Hugging Face, as a full snapshot on each run.

API listings -> Parquet in GCS -> BigQuery, replacing the last snapshot.
"""

from __future__ import annotations

import json
import os
import re
import time
from collections.abc import Iterator
from dataclasses import dataclass

import dlt
from dlt.extract import DltResource
from dlt.sources.helpers.requests import Response
from dlt.sources.helpers.rest_client import RESTClient
from dlt.sources.helpers.rest_client.paginators import HeaderLinkPaginator

from pipelines import common

NAME = "hugging_face"
API = "https://huggingface.co/api"
PAGE_SIZE = 1000
RESERVE = 10  # requests left unused in each rate-limit window, as the three tables load at once

# A repo is active if it reaches either floor.
FLOORS = {"downloads": 100, "likes": 5}

COMMON_FIELDS = ["author", "likes", "trendingScore", "tags", "createdAt", "lastModified", "sha"]
DOWNLOAD_FIELDS = ["downloads", "downloadsAllTime", "gated"]


@dataclass(frozen=True)
class Kind:
    """One type of repo, which becomes one table."""

    sorts: list[str]  # read one listing per sort order, each down to its floor
    fields: list[str]
    min_rows: int  # about half of a normal snapshot; fewer means something went wrong


KINDS = {
    "models": Kind(
        ["downloads", "likes"],
        [*COMMON_FIELDS, *DOWNLOAD_FIELDS, "pipeline_tag", "library_name"],
        150_000,
    ),
    "datasets": Kind(
        ["downloads", "likes"], [*COMMON_FIELDS, *DOWNLOAD_FIELDS, "description"], 120_000
    ),
    # Spaces have no download counts, so likes are their only sign of activity.
    "spaces": Kind(["likes"], [*COMMON_FIELDS, "sdk", "cardData"], 8_000),
}


def pause_at_rate_limit(response: Response, *args, **kwargs) -> None:
    """Wait for the next window when the request allowance is nearly used up."""
    match = re.search(r"r=(\d+);\s*t=(\d+)", response.headers.get("ratelimit", ""))
    if match and int(match[1]) <= RESERVE:
        print(f"  Pausing {match[2]}s for the Hugging Face rate limit", flush=True)
        time.sleep(int(match[2]) + 1)


def raise_for_status(response: Response, *args, **kwargs) -> None:
    response.raise_for_status()


def read_listing(client: RESTClient, kind: str, sort: str) -> Iterator[list[dict]]:
    """Read repos from the highest value of `sort` down to its floor."""
    floor = FLOORS[sort]
    params = {
        "sort": sort,
        "direction": "-1",
        "limit": PAGE_SIZE,
        "expand[]": KINDS[kind].fields,
    }
    hooks = {"response": [pause_at_rate_limit, raise_for_status]}
    for page in client.paginate(kind, params=params, hooks=hooks):
        rows = [repo for repo in page if (repo.get(sort) or 0) >= floor]
        if rows:
            yield rows
        if len(rows) < len(page):
            return
    raise RuntimeError(f"The {kind} listing by {sort} ended before reaching the floor of {floor}")


def to_row(repo: dict) -> dict:
    """Make each field one consistent type. BigQuery can't load JSON columns from Parquet, so lists
    and objects are stored as JSON text."""
    for field in ("tags", "cardData"):
        if repo.get(field) is not None:
            repo[field] = json.dumps(repo[field], ensure_ascii=False)
    if "gated" in repo:  # false, "auto" or "manual"
        repo["gated"] = str(repo["gated"]).lower()
    return repo


def table(kind: str) -> DltResource:
    def rows() -> Iterator[list[dict]]:
        token = os.environ.get("HF_TOKEN")
        client = RESTClient(
            API,
            headers={"Authorization": f"Bearer {token}"} if token else None,
            paginator=HeaderLinkPaginator(),
            data_selector="$",
        )
        # The listings overlap, and repos can move between pages during a run.
        seen: set[str] = set()
        for sort in KINDS[kind].sorts:
            for page in read_listing(client, kind, sort):
                new = {repo["id"]: repo for repo in page if repo["id"] not in seen}
                seen.update(new)
                yield [to_row(repo) for repo in new.values()]
        # Raising here stops the run before anything is loaded, so the last snapshot stays.
        if len(seen) < KINDS[kind].min_rows:
            raise RuntimeError(
                f"Only {len(seen):,} {kind} found, expected at least {KINDS[kind].min_rows:,}"
            )

    return dlt.resource(
        rows,
        name=kind,
        primary_key="id",
        write_disposition="replace",
        max_table_nesting=0,
        # The API sends 34 or 34.5. Without this, dlt splits the two into separate columns.
        columns={"trendingScore": {"data_type": "double"}},
        parallelized=True,
    )


@dlt.source(name=NAME)
def active_repos() -> list[DltResource]:
    return [table(kind) for kind in KINDS]


def run(run: common.Run) -> None:
    common.load(common.build_pipeline(run, via_gcs=True), active_repos(), run)
