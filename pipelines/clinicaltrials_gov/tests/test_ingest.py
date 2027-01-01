import json
from urllib.parse import parse_qs, urlparse

import pytest
from requests import Response, Session

from pipelines.clinicaltrials_gov.ingest import pipeline as trials
from shared.settings import Run


def make_study(number, updated, title="First title"):
    """A trial cut down to the parts that matter, in the API's own shape."""
    nct_id = f"NCT{number:08}"
    return {
        "protocolSection": {
            "identificationModule": {"nctId": nct_id, "briefTitle": title},
            "statusModule": {"lastUpdatePostDateStruct": {"date": updated}},
            "designModule": {"designInfo": {"maskingInfo": {"whoMasked": ["CARE_PROVIDER"]}}},
            "conditionsModule": {"conditions": ["Sepsis", "Shock"]},
            "contactsLocationsModule": {
                "locations": [{"city": "Boston", "contacts": [{"name": "A"}]}]
            },
        },
        "resultsSection": {"participantFlowModule": {"groups": [{"id": "G1"}]}},
        "hasResults": True,
    }


@pytest.fixture
def api(monkeypatch):
    """A stand-in for the API that filters by date and serves two trials per page."""

    class Api:
        studies = []
        requests = []

        def send(self, session, request, **kwargs):
            params = {k: v[0] for k, v in parse_qs(urlparse(request.url).query).items()}
            self.requests.append(params)
            start = params["filter.advanced"].split("RANGE[")[1].split(",")[0]
            found = [
                s
                for s in self.studies
                if s["protocolSection"]["statusModule"]["lastUpdatePostDateStruct"]["date"] >= start
            ]
            offset = int(params.get("pageToken", 0))
            page = {"studies": found[offset : offset + 2]}
            if offset + 2 < len(found):
                page["nextPageToken"] = str(offset + 2)
            response = Response()
            response.status_code = 200
            response.url = request.url
            response._content = json.dumps(page).encode()
            return response

    stub = Api()
    stub.requests = []
    monkeypatch.setattr(Session, "send", lambda session, req, **kw: stub.send(session, req, **kw))
    return stub


def test_every_page_is_loaded(local, api):
    api.studies = [make_study(n, "2026-01-01") for n in range(5)]
    trials.run(Run(trials.NAME))
    assert local("select count(*), count(distinct nct_id) from src__studies") == [(5, 5)]
    assert [r.get("pageToken") for r in api.requests] == [None, "2", "4"]


def test_the_next_run_starts_a_week_before_the_last_update(local, api):
    api.studies = [make_study(1, "2026-01-01"), make_study(2, "2026-03-20")]
    trials.run(Run(trials.NAME))
    trials.run(Run(trials.NAME))
    starts = [r["filter.advanced"] for r in api.requests]
    assert starts == [
        "AREA[LastUpdatePostDate]RANGE[1999-01-01,MAX]",
        "AREA[LastUpdatePostDate]RANGE[2026-03-13,MAX]",
    ]
    assert local("select count(*) from src__studies") == [(2,)]


def test_an_updated_trial_replaces_its_old_version(local, api):
    api.studies = [make_study(1, "2026-03-20"), make_study(2, "2026-03-20")]
    trials.run(Run(trials.NAME))
    # Same date as before, which a cursor without an overlap would miss.
    api.studies[0] = make_study(1, "2026-03-20", title="Second title")
    trials.run(Run(trials.NAME))
    title = "protocol_section__identification_module__brief_title"
    titles = local(f"select {title} from src__studies order by nct_id")
    assert titles == [("Second title",), ("First title",)]
    conditions = "src__studies__protocol_section__conditions_module__conditions"
    assert local(f"select count(*) from {conditions}") == [(4,)]


def test_full_drops_trials_that_no_longer_match(local, api):
    api.studies = [make_study(1, "2026-03-20"), make_study(2, "2026-03-20")]
    trials.run(Run(trials.NAME))
    api.studies = api.studies[:1]
    trials.run(Run(trials.NAME))
    assert local("select count(*) from src__studies") == [(2,)]
    trials.run(Run(trials.NAME, full=True))
    assert local("select count(*) from src__studies") == [(1,)]


def test_results_stay_as_json_and_nesting_is_limited(local, api):
    api.studies = [make_study(1, "2026-03-20")]
    trials.run(Run(trials.NAME))
    tables = {
        name
        for (name,) in local("select table_name from information_schema.tables")
        if name.startswith("src__studies")
    }
    locations = "src__studies__protocol_section__contacts_locations_module__locations"
    assert tables == {
        "src__studies",
        "src__studies__protocol_section__conditions_module__conditions",
        locations,
        f"{locations}__contacts",
    }
    [(results,)] = local("select results_section from src__studies")
    assert json.loads(results) == {"participantFlowModule": {"groups": [{"id": "G1"}]}}
    masking = "protocol_section__design_module__design_info__masking_info"
    [(masking_info,)] = local(f"select {masking} from src__studies")
    assert json.loads(masking_info) == {"whoMasked": ["CARE_PROVIDER"]}
