import io
import json
from datetime import date

import pyarrow as pa
import pyarrow.parquet as pq
import pytest
import requests

from pipelines.hugging_face.ingest import pipeline as hf
from shared.ingest import downloads, raw_files
from shared.settings import Run

FILES = {"model": "models.parquet", "dataset": "datasets.parquet", "space": "spaces.parquet"}


def parquet(rows):
    table = pa.Table.from_pylist(rows)
    # hub-stats stores its text as large_string.
    large = [
        field.with_type(pa.large_string()) if field.type == pa.string() else field
        for field in table.schema
    ]
    sink = io.BytesIO()
    pq.write_table(table.cast(pa.schema(large)), sink)
    return sink.getvalue()


def asset(number, likes=1, **extra):
    row = {"_id": f"k{number}", "id": f"org/a{number}", "downloads": 10, "downloadsAllTime": 100}
    return row | {"likes": likes, "trendingScore": 0.5} | extra


class Response:
    def __init__(self, body=None, next_url=None, headers=None):
        self.body, self.headers = body, headers or {}
        self.links = {"next": {"url": next_url}} if next_url else {}

    def json(self):
        return self.body

    def iter_content(self, chunk_size):
        yield self.body

    def __enter__(self):
        return self

    def __exit__(self, *error):
        return False


class FakeHub:
    """hub-stats as a list of commits, and the Spaces API as a list of pages."""

    def __init__(self):
        self.commits = []  # oldest first: (id, day, {file name: bytes} that it changed)
        self.pages = [[{"_id": "s1", "id": "org/demo", "models": ["org/a1"], "datasets": []}]]
        self.page_headers = {}
        self.downloaded = []
        self.tokens = {}  # the login each address was sent

    def publish(self, day, **files):
        """One commit per file, as hub-stats does it. publish(day, model=[rows])"""
        for kind, rows in files.items():
            commit = f"{len(self.commits):08d}{kind}"
            self.commits.append((commit, day, {FILES[kind]: parquet(rows)}))

    def state(self, revision):
        """Every file as it was at a commit: its bytes and the commit that last changed it."""
        found = {}
        for commit, day, files in self.commits:
            for name, content in files.items():
                found[name] = (content, commit, day)
            if commit == revision:
                break
        return found

    def file(self, url):
        revision, name = url.split("/resolve/")[1].split("/")
        return self.state(revision)[name][0]

    def post(self, url, json, headers):
        self.tokens[url] = headers.get("Authorization")
        revision = url.rsplit("/", 1)[1]
        return Response(
            [
                {"path": name, "lastCommit": {"id": commit, "date": f"{day}T13:00:00.000Z"}}
                for name, (_, commit, day) in self.state(revision).items()
                if name in json["paths"]
            ]
        )

    def get(self, url, params=None, headers=None, stream=False):
        self.tokens[url] = headers.get("Authorization")
        if stream:
            self.downloaded.append(url)
            return Response(self.file(url))
        if "/commits/" in url:  # newest first, two to a page
            newest = [{"id": c, "date": f"{d}T13:00:00.000Z"} for c, d, _ in self.commits[::-1]]
            start = int(url.partition("?p=")[2] or 0)
            more = f"{url.partition('?')[0]}?p={start + 2}" if start + 2 < len(newest) else None
            return Response(newest[start : start + 2], more)
        page = int(url.partition("?cursor=")[2] or 0)
        more = f"{url.partition('?')[0]}?cursor={page + 1}" if page + 1 < len(self.pages) else None
        return Response(self.pages[page], more, self.page_headers)


@pytest.fixture
def hub():
    """One copy in each of two quarters, and a later one."""
    fake = FakeHub()
    fake.publish("2024-10-01", model=[asset(1)], dataset=[asset(2)], space=[asset(3)])
    fake.publish("2024-11-05", model=[asset(1, likes=2)])
    fake.publish(
        "2025-01-02", model=[asset(1, likes=3)], dataset=[asset(2, 3)], space=[asset(3, 3)]
    )
    fake.publish(
        "2025-02-03", model=[asset(1, likes=4)], dataset=[asset(2, 4)], space=[asset(3, 4)]
    )
    return fake


@pytest.fixture
def ingest(local, hub, monkeypatch):
    """Load from the fake hub into a local file, and get a function that queries it."""
    saved = []
    monkeypatch.setattr(hf, "MIN_ROWS", dict(hf.MIN_ROWS) | dict.fromkeys(CATALOG, 1))
    monkeypatch.setattr(hf, "requests", hub)
    monkeypatch.setattr(hf, "open_remote", lambda url: io.BytesIO(hub.file(url)))
    monkeypatch.setattr(hf, "today", lambda: date(2025, 2, 10))
    monkeypatch.setattr(
        raw_files, "save_raw", lambda run, filename, content: saved.append(filename)
    )

    def go(**options):
        hf.run(Run(hf.NAME, **options))
        return local

    go.saved = saved
    return go


CATALOG = ["src__models", "src__datasets", "src__spaces"]
HISTORY = (
    "select asset_type, cast(catalog_date as varchar), likes from src__engagement_history"
    " order by asset_type, catalog_date"
)


def count(query, table):
    return query(f"select count(*) from {table}")[0][0]


def test_the_minimums_are_the_readmes():
    assert hf.MIN_ROWS == {
        "src__models": 3_000_000,
        "src__datasets": 1_100_000,
        "src__spaces": 1_400_000,
        "src__space_links": 1,
        "src__engagement_history": 0,  # only changes are loaded
    }


@pytest.mark.parametrize("full", [False, True])
def test_a_second_run_adds_no_duplicates(ingest, full):
    query = ingest()
    first = {table: count(query, table) for table in hf.MIN_ROWS}
    ingest(full=full)
    assert {table: count(query, table) for table in hf.MIN_ROWS} == first


def test_every_asset_is_loaded_as_the_source_gives_it(ingest, hub):
    duplicated = asset(7, downloads=0, trendingScore=0.0)
    hub.publish("2025-02-04", model=[asset(1), duplicated, duplicated | {"trendingScore": 1.0}])
    query = ingest()
    assert query("select _id, downloads from src__models order by _id, trending_score") == [
        ("k1", 10),
        ("k7", 0),
        ("k7", 0),
    ]


def test_each_asset_gets_a_link_to_its_page(ingest):
    query = ingest()
    assert query("select url from src__models") == [("https://huggingface.co/org/a1",)]
    assert query("select url from src__datasets") == [("https://huggingface.co/datasets/org/a2",)]
    assert query("select url from src__spaces") == [("https://huggingface.co/spaces/org/a3",)]


def test_nested_fields_are_kept_as_json_text(ingest, hub):
    nested = asset(1, tags=["a", "b"], safetensors={"total": 5})
    hub.publish("2025-02-04", model=[nested, asset(2, tags=None, safetensors=None)])
    query = ingest()
    rows = query("select tags, safetensors from src__models order by _id")
    assert [json.loads(value) for value in rows[0]] == [["a", "b"], {"total": 5}]
    assert rows[1] == (None, None)


def test_the_catalog_is_replaced_by_the_latest_copy(ingest, hub):
    ingest()
    hub.publish("2025-02-05", model=[asset(8)])
    query = ingest()
    assert query("select _id from src__models") == [("k8",)]


@pytest.mark.parametrize("table", CATALOG)
def test_a_short_table_keeps_the_old_data(ingest, hub, monkeypatch, table):
    query = ingest()
    before = query(HISTORY)
    hub.publish("2025-02-05", model=[asset(8)], dataset=[asset(8)], space=[asset(8)])
    monkeypatch.setattr(hf, "MIN_ROWS", hf.MIN_ROWS | {table: 2})
    with pytest.raises(Exception, match=f"{table} has 1 rows, fewer than the minimum of 2"):
        ingest()
    assert query("select _id from src__models") == [("k1",)]
    assert query(HISTORY) == before


def test_no_space_links_keeps_the_old_data(ingest, hub):
    query = ingest()
    hub.pages = [[{"_id": "s1", "id": "org/demo"}]]
    with pytest.raises(Exception, match="src__space_links has 0 rows"):
        ingest()
    assert count(query, "src__space_links") == 1


def test_space_links_have_one_row_per_space_and_asset_across_pages(ingest, hub):
    hub.pages = [
        [{"_id": "s1", "id": "o/one", "models": ["o/m", "o/m"], "datasets": ["o/d"]}],
        [{"_id": "s2", "id": "o/none"}],
        [{"_id": "s3", "id": "o/two", "models": ["o/m"]}],
    ]
    query = ingest()
    assert query(
        "select _id, space_id, asset_type, asset_id from src__space_links order by _id, asset_type"
    ) == [
        ("s1", "o/one", "dataset", "o/d"),
        ("s1", "o/one", "model", "o/m"),
        ("s3", "o/two", "model", "o/m"),
    ]


def test_it_waits_when_the_api_says_the_limit_is_near(ingest, hub, monkeypatch):
    waits = []
    monkeypatch.setattr(hf.time, "sleep", waits.append)
    hub.page_headers = {"ratelimit": '"api";r=400;t=250'}
    ingest()
    assert waits == []
    hub.page_headers = {"ratelimit": '"api";r=3;t=20'}
    ingest()
    assert waits == [21]


def test_history_starts_with_the_first_copy_of_each_quarter_and_adds_the_latest(ingest):
    query = ingest()
    assert query(HISTORY) == [
        ("dataset", "2024-10-01", 1),
        ("dataset", "2025-01-02", 3),
        ("dataset", "2025-02-03", 4),
        ("model", "2024-10-01", 1),
        ("model", "2025-01-02", 3),
        ("model", "2025-02-03", 4),
        ("space", "2024-10-01", 1),
        ("space", "2025-01-02", 3),
        ("space", "2025-02-03", 4),
    ]


@pytest.mark.parametrize("full", [False, True])
def test_a_run_adds_the_latest_copy_and_changes_no_other_date(ingest, hub, full):
    query = ingest()
    before = query(HISTORY)
    # Only the models have a new copy, so the other two keep their rows of the last date.
    hub.publish("2025-02-05", model=[asset(1, likes=9)])
    query = ingest(full=full)
    assert query(HISTORY) == sorted([*before, ("model", "2025-02-05", 9)])
    ingest(full=full)
    assert query(HISTORY) == sorted([*before, ("model", "2025-02-05", 9)])


def test_history_keeps_only_the_numbers_and_leaves_missing_ones_empty(ingest, hub):
    old = {"_id": "k1", "id": "org/a1", "likes": 5, "trendingScore": 1.5, "author": "org"}
    first = FakeHub()
    first.publish("2024-10-01", model=[old], dataset=[old], space=[old])
    hub.commits[:3] = first.commits
    query = ingest()
    columns = query(
        "select column_name from information_schema.columns"
        " where table_name = 'src__engagement_history'"
    )
    assert {name for (name,) in columns if not name.startswith("_dlt")} == {
        "asset_type",
        "_id",
        "id",
        "catalog_date",
        "downloads",
        "downloads_all_time",
        "likes",
        "trending_score",
    }
    assert query(
        "select downloads, downloads_all_time, likes, trending_score from src__engagement_history"
        " where asset_type = 'model' and catalog_date = '2024-10-01'"
    ) == [(None, None, 5, 1.5)]


def test_history_reads_copies_that_store_text_differently(ingest, hub):
    commit, day, _ = hub.commits[0]
    sink = io.BytesIO()
    pq.write_table(pa.Table.from_pylist([asset(5)]), sink)  # plain string, as old copies have
    hub.commits[0] = (commit, day, {"models.parquet": sink.getvalue()})
    query = ingest()
    assert count(query, "src__engagement_history") == 9


def test_history_has_one_row_per_asset_and_date(ingest, hub):
    low = asset(1, trendingScore=0.0)
    hub.publish("2025-02-05", model=[low, low | {"trendingScore": 2.0}, asset(2)])
    query = ingest()
    assert query(
        "select _id, trending_score from src__engagement_history"
        " where asset_type = 'model' and catalog_date = '2025-02-05' order by _id"
    ) == [("k1", 2.0), ("k2", 0.5)]


def test_a_failed_load_adds_the_history_next_time(ingest, monkeypatch):
    monkeypatch.setattr(hf, "MIN_ROWS", hf.MIN_ROWS | {"src__models": 99})
    with pytest.raises(Exception, match="src__models"):
        ingest()
    monkeypatch.setattr(hf, "MIN_ROWS", hf.MIN_ROWS | {"src__models": 1})
    assert count(ingest(), "src__engagement_history") == 9


def test_only_the_latest_originals_are_saved_and_downloaded(ingest, hub):
    ingest()
    latest = [commit for commit, _, _ in hub.commits[-3:]]
    assert ingest.saved == [
        f"{kind}s_{commit[:8]}.parquet" for kind, commit in zip(FILES, latest, strict=True)
    ]
    assert [url.split("/resolve/")[1] for url in hub.downloaded] == [
        f"{commit}/{FILES[kind]}" for kind, commit in zip(FILES, latest, strict=True)
    ]


def test_one_commit_can_change_several_files(ingest, hub):
    files = {"models.parquet": [asset(8)], "datasets.parquet": [asset(9)]}
    hub.commits.append(("allatonce", "2025-02-05", {k: parquet(v) for k, v in files.items()}))
    query = ingest()
    assert query("select _id from src__models") == [("k8",)]
    assert query("select _id from src__datasets") == [("k9",)]


def test_a_limited_run_downloads_nothing(ingest, hub):
    query = ingest(limit=1)
    assert hub.downloaded == []
    assert count(query, "src__models") == 1


def test_a_missing_file_fails(ingest, hub):
    hub.commits = [c for c in hub.commits if "spaces.parquet" not in c[2]]
    with pytest.raises(ValueError, match="no spaces.parquet"):
        ingest()


def test_a_copy_without_an_id_fails(ingest, hub):
    hub.publish("2025-02-05", model=[{"_id": "k1", "likes": 1}])
    with pytest.raises(Exception, match="id"):
        ingest()


def test_only_hugging_face_gets_the_token(ingest, hub, monkeypatch):
    monkeypatch.setenv("HF_TOKEN", "hunter2")
    hub.pages = [[], [{"_id": "s1", "id": "o/one", "models": ["o/m"]}]]
    answer = hub.get

    def get(url, **options):
        response = answer(url, **options)
        if url == f"{hf.API}/spaces":
            response.links = {"next": {"url": "https://example.com/api/spaces?cursor=1"}}
        return response

    monkeypatch.setattr(hub, "get", get)
    query = ingest()
    assert count(query, "src__space_links") == 1  # the link was followed
    assert hub.tokens.pop("https://example.com/api/spaces?cursor=1") is None
    assert set(hub.tokens.values()) == {"Bearer hunter2"}


@pytest.mark.parametrize(
    "url",
    [
        "http://huggingface.co/api",
        "https://huggingface.co.example.com/api",
        "https://huggingface.co@example.com/api",
        "https://example.com\\@huggingface.co/api",
    ],
)
def test_an_address_that_only_looks_like_hugging_face_gets_no_token(monkeypatch, url):
    monkeypatch.setenv("HF_TOKEN", "hunter2")
    assert hf.headers(url) == {}


def test_a_redirect_to_another_site_gets_no_token(monkeypatch, tmp_path):
    """Hugging Face redirects each download to its file servers."""
    monkeypatch.setenv("HF_TOKEN", "hunter2")
    sent = []

    def send(adapter, request, **options):
        sent.append((request.url, request.headers.get("Authorization")))
        response = requests.Response()
        response.request, response.url = request, request.url
        response.status_code, response.raw = 200, io.BytesIO(b"data")
        if len(sent) == 1:
            response.status_code, response.raw = 302, io.BytesIO()
            response.headers["location"] = "https://files.example.com/file"
        return response

    monkeypatch.setattr(requests.adapters.HTTPAdapter, "send", send)
    hf.download(f"{hf.HUB}/file", tmp_path / "file")
    assert (tmp_path / "file").read_bytes() == b"data"
    assert sent == [
        ("https://huggingface.co/file", "Bearer hunter2"),
        ("https://files.example.com/file", None),
    ]


def test_a_file_over_the_limit_stops_the_load(ingest, hub, monkeypatch):
    query = ingest()
    hub.publish("2025-02-05", model=[asset(8)])
    monkeypatch.setattr(downloads.save, "__defaults__", (10,))
    with pytest.raises(downloads.TooLarge, match=r"downloading https://.*/models\.parquet"):
        ingest()
    assert query("select _id from src__models") == [("k1",)]
