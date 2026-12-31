import json
from dataclasses import replace
from urllib.parse import parse_qs, urlparse

import pytest
from requests import Response, Session

from pipelines import common
from pipelines.hugging_face import pipeline as hf


def repo(name, likes=0, **fields):
    return {"id": name, "likes": likes, "tags": ["a", "b"], "trendingScore": 1, **fields}


@pytest.fixture
def api(monkeypatch):
    """A stand-in for the API. Listings are keyed by (kind, sort), each a list of pages."""

    class Api:
        listings = {
            ("models", "downloads"): [
                [repo("m1", 9, downloads=500, gated=False), repo("m2", 1, downloads=300)],
                [repo("m3", 0, downloads=100, gated="auto"), repo("m4", 0, downloads=99)],
                [repo("never-read", 0, downloads=1)],
            ],
            ("models", "likes"): [[repo("m1", 9, downloads=500), repo("m5", 5), repo("m6", 4)]],
            ("datasets", "downloads"): [[repo("d1", 0, downloads=100), repo("d2", downloads=0)]],
            ("datasets", "likes"): [[repo("d3", 5, trendingScore=1.5), repo("d2", 0)]],
            ("spaces", "likes"): [[repo("s1", 7, cardData={"sdk": "docker"}), repo("s2", 4)]],
        }
        requests = []
        headers = {}
        fail_on = None

        def send(self, session, request, **kwargs):
            url = urlparse(request.url)
            query = parse_qs(url.query)
            kind, sort = url.path.split("/")[-1], query["sort"][0]
            number = int(query.get("page", ["0"])[0])
            self.requests.append((kind, sort, number))
            pages = self.listings[kind, sort]
            response = Response()
            response.url = request.url
            response.status_code = 404 if self.fail_on == (kind, sort, number) else 200
            response._content = json.dumps(pages[number]).encode()
            response.headers.update(self.headers)
            if number + 1 < len(pages):
                following = f"{hf.API}/{kind}?sort={sort}&page={number + 1}"
                response.headers["Link"] = f'<{following}>; rel="next"'
            for hook in request.hooks["response"]:
                hook(response)
            return response

    stub = Api()
    stub.listings, stub.requests = dict(Api.listings), []
    monkeypatch.setattr(Session, "send", lambda session, req, **kw: stub.send(session, req, **kw))
    small = {name: replace(kind, min_rows=1) for name, kind in hf.KINDS.items()}
    monkeypatch.setattr(hf, "KINDS", small)
    return stub


def ids(query, table):
    return [name for (name,) in query(f"select id from {table} order by id")]


def test_keeps_repos_above_either_floor_once(local, api):
    hf.run(common.Run(hf.NAME))
    assert ids(local, "models") == ["m1", "m2", "m3", "m5"]
    assert ids(local, "datasets") == ["d1", "d3"]
    assert ids(local, "spaces") == ["s1"]
    assert ("models", "downloads", 2) not in api.requests  # stopped at the floor


def test_a_second_run_replaces_the_first(local, api):
    hf.run(common.Run(hf.NAME))
    api.listings["spaces", "likes"] = [[repo("s9", 8), repo("s2", 4)]]
    hf.run(common.Run(hf.NAME))
    assert ids(local, "spaces") == ["s9"]
    assert ids(local, "models") == ["m1", "m2", "m3", "m5"]


def test_fields_have_one_type(local, api):
    hf.run(common.Run(hf.NAME))
    assert local("select gated from models where id in ('m1', 'm3') order by id") == [
        ("false",),
        ("auto",),
    ]
    assert local("select trending_score from datasets order by id") == [(1.0,), (1.5,)]
    assert local("select tags, card_data from spaces") == [('["a", "b"]', '{"sdk": "docker"}')]
    columns = local("select column_name from information_schema.columns")
    assert not [name for (name,) in columns if "__v_" in name]


@pytest.mark.parametrize("problem", ["bad page", "too few rows", "listing ends early"])
def test_a_bad_run_leaves_the_last_snapshot(local, api, monkeypatch, problem):
    hf.run(common.Run(hf.NAME))
    api.listings["spaces", "likes"] = [[repo("s9", 8), repo("s2", 4)]]
    if problem == "bad page":
        api.fail_on = ("models", "downloads", 1)
    elif problem == "too few rows":
        monkeypatch.setitem(hf.KINDS, "datasets", replace(hf.KINDS["datasets"], min_rows=100))
    else:
        api.listings["datasets", "likes"] = [[repo("d3", 5)]]
    with pytest.raises(Exception, match="404|Only 2 datasets|ended before reaching"):
        hf.run(common.Run(hf.NAME))
    assert ids(local, "spaces") == ["s1"]


@pytest.mark.parametrize(("left", "waits"), [(11, []), (10, [43]), (0, [43])])
def test_pauses_when_the_allowance_is_nearly_used(monkeypatch, left, waits):
    slept = []
    monkeypatch.setattr(hf.time, "sleep", slept.append)
    response = Response()
    response.headers["ratelimit"] = f'"api";r={left};t=42'
    hf.pause_at_rate_limit(response)
    assert slept == waits
