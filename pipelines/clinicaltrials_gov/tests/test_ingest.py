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
    """A stand-in for the API that serves two trials per page."""

    class Api:
        studies = []
        requests = []

        def send(self, session, request, **kwargs):
            params = {k: v[0] for k, v in parse_qs(urlparse(request.url).query).items()}
            self.requests.append(params)
            offset = int(params.get("pageToken", 0))
            page = {"studies": self.studies[offset : offset + 2]}
            if offset + 2 < len(self.studies):
                page["nextPageToken"] = str(offset + 2)
            response = Response()
            response.status_code = 200
            response.url = request.url
            response._content = json.dumps(page).encode()
            return response

    stub = Api()
    stub.requests = []
    monkeypatch.setattr(Session, "send", lambda session, req, **kw: stub.send(session, req, **kw))
    monkeypatch.setattr(trials, "MIN_ROWS", {"src__studies": 1})
    return stub


def test_every_page_is_loaded(local, api):
    api.studies = [make_study(n, "2026-01-01") for n in range(5)]
    trials.run(Run(trials.NAME))
    assert local("select count(*), count(distinct nct_id) from src__studies") == [(5, 5)]
    assert [r.get("pageToken") for r in api.requests] == [None, "2", "4"]


@pytest.mark.parametrize("full", [False, True])
def test_a_second_run_replaces_the_first(local, api, full):
    api.studies = [make_study(1, "2026-03-20"), make_study(2, "2026-03-20")]
    trials.run(Run(trials.NAME))
    # The first trial changes, even though its date doesn't. The second leaves the source.
    api.studies = [make_study(1, "2026-03-20", title="Second title")]
    trials.run(Run(trials.NAME, full=full))
    title = "protocol_section__identification_module__brief_title"
    assert local(f"select nct_id, {title} from src__studies") == [("NCT00000001", "Second title")]
    conditions = "src__studies__protocol_section__conditions_module__conditions"
    assert local(f"select count(*) from {conditions}") == [(2,)]


@pytest.mark.parametrize("full", [False, True])
def test_too_few_trials_keeps_the_old_ones(local, api, monkeypatch, full):
    api.studies = [make_study(n, "2026-03-20") for n in range(3)]
    monkeypatch.setattr(trials, "MIN_ROWS", {"src__studies": 3})
    trials.run(Run(trials.NAME))
    api.studies = api.studies[:2]
    with pytest.raises(ValueError, match="src__studies has 2 rows"):
        trials.run(Run(trials.NAME, full=full))
    assert local("select count(*) from src__studies") == [(3,)]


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
