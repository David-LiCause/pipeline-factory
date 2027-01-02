"""The saved results, read from a local file with the real tables."""

import time
from concurrent.futures import ThreadPoolExecutor

import psycopg2
import pytest
from fastapi.testclient import TestClient
from pipeline_factory_api import database, metrics
from pipeline_factory_api.database import URL_VAR
from pipeline_factory_api.main import app
from pipeline_factory_api.routes import metrics as route

from shared.encryption import SUPABASE_CERTIFICATE

client = TestClient(app)
GITHUB_RUN = "https://github.com/o/r/actions/runs/"
NAME = "cms_medicare_ncd"  # has an ingest and a transform, and no export


def get(name: str = NAME) -> dict:
    response = client.get(f"/api/pipelines/{name}/metrics")
    assert response.status_code == 200
    return response.json()


def test_no_results_yet(results):
    results.run("ingest", pipeline="hugging_face")
    results.run("tests", pipeline="hugging_face")
    assert get() == {
        "problem": None,
        "cost": {"run": None, "newer": None, "last_saved_at": None},
        "coverage": {"run": None, "newer": None},
        "integration": {"run": None, "newer": None},
        "can_run": [],
    }


def test_an_unknown_pipeline_is_not_found(results):
    assert client.get("/api/pipelines/nope/metrics").status_code == 404


def test_the_steps_of_one_run_add_up(results):
    results.run("ingest", cost_usd=0.25)
    results.run("transform", hours=1, cost_usd=0.5, full_run=True)
    cost = get()["cost"]
    assert cost["run"] == {
        "env": "dev",
        "started_at": "2027-01-02T00:00:00Z",
        "full_run": True,
        "actions_url": f"{GITHUB_RUN}1",
        "steps": [
            {"step": "ingest", "status": "passed", "cost_usd": 0.25},
            {"step": "transform", "status": "passed", "cost_usd": 0.5},
        ],
        "missing": [],
        "total_usd": 0.75,
    }
    assert cost["newer"] is None
    assert cost["last_saved_at"] == "2027-01-02T01:00:00Z"


def test_nothing_billed_is_not_the_same_as_unknown(results):
    results.run("ingest", cost_usd=0)
    results.run("transform", cost_usd=0)
    assert get()["cost"]["run"]["total_usd"] == 0
    results.run("ingest", 2, cost_usd=0)
    results.run("transform", 2, cost_usd=None)
    route.kept.clear()  # as if a minute had passed
    cost = get()["cost"]
    assert cost["run"]["actions_url"] == f"{GITHUB_RUN}1"
    assert [step["cost_usd"] for step in cost["newer"]["steps"]] == [0, None]
    assert cost["newer"]["total_usd"] is None


@pytest.mark.parametrize(
    "transform", [None, {"status": "failed", "cost_usd": 1}, {"cost_usd": None}]
)
def test_an_incomplete_run_has_no_total(results, transform):
    results.run("ingest", cost_usd=1)
    if transform:
        results.run("transform", **transform)
    run = get()["cost"]["run"]
    assert run["total_usd"] is None
    assert run["missing"] == ([] if transform else ["transform"])


def test_steps_of_different_runs_never_add_up(results):
    results.run("ingest", 1, cost_usd=1)
    results.run("transform", 2, cost_usd=1)
    cost = get()["cost"]
    assert (cost["run"]["missing"], cost["newer"]) == (["ingest"], None)
    assert cost["run"]["total_usd"] is None


def test_a_rerun_replaces_the_step_that_failed(results):
    results.run("ingest", cost_usd=1)
    results.run("transform", hours=1, status="failed", cost_usd=4)
    results.run("transform", hours=2, attempt=2, cost_usd=2)
    run = get()["cost"]["run"]
    assert [step["status"] for step in run["steps"]] == ["passed", "passed"]
    assert run["total_usd"] == 3


def test_prd_is_shown_if_it_has_any_results(results):
    for step in ("ingest", "transform"):
        results.run(step, 1, env="prd", cost_usd=1)
        results.run(step, 2, cost_usd=5)
    cost = get()["cost"]
    assert (cost["run"]["env"], cost["run"]["total_usd"], cost["newer"]) == ("prd", 2, None)
    # A dev run that the button started still counts as saved.
    assert cost["last_saved_at"] == "2027-01-03T00:00:00Z"


def test_an_integration_test_passes_if_every_step_passed(results):
    results.run("ingest")
    results.run("transform", hours=1, cost_usd=None)  # an unknown cost isn't a failure
    assert get()["integration"] == {
        "run": {
            "status": "passed",
            "started_at": "2027-01-02T00:00:00Z",
            "actions_url": f"{GITHUB_RUN}1",
            "failed": [],
            "missing": [],
        },
        "newer": None,
    }


@pytest.mark.parametrize(
    ("steps", "failed", "missing"),
    [
        ({"ingest": "passed", "transform": "failed"}, ["transform"], []),
        ({"ingest": "failed"}, ["ingest"], ["transform"]),
    ],
)
def test_an_integration_test_fails_if_a_step_failed(results, steps, failed, missing):
    results.run("ingest", 1)
    results.run("transform", 1)
    for step, status in steps.items():
        results.run(step, 2, status=status)
    found = get()["integration"]
    assert (found["run"]["status"], found["newer"]) == ("failed", None)
    assert (found["run"]["failed"], found["run"]["missing"]) == (failed, missing)


def test_an_integration_test_with_a_missing_step_never_counts_as_passed(results):
    results.run("ingest", 1)
    run = get()["integration"]["run"]
    assert (run["status"], run["missing"]) == ("incomplete", ["transform"])


def test_a_single_step_does_not_replace_the_last_integration_test(results):
    results.run("ingest", 1)
    results.run("transform", 1)
    results.run("ingest", 2)
    found = get()["integration"]
    assert (found["run"]["status"], found["run"]["actions_url"]) == ("passed", f"{GITHUB_RUN}1")
    assert (found["newer"]["status"], found["newer"]["missing"]) == ("incomplete", ["transform"])


def test_a_rerun_can_turn_a_failed_integration_test_into_a_pass(results):
    results.run("ingest")
    results.run("transform", hours=1, status="failed")
    results.run("transform", hours=2, attempt=2)
    assert get()["integration"]["run"]["status"] == "passed"


def test_a_run_in_prd_is_not_an_integration_test(results):
    for step in ("ingest", "transform"):
        results.run(step, env="prd")
    assert get()["integration"] == {"run": None, "newer": None}


def test_a_pipeline_without_a_transform_has_no_integration_test(results):
    results.run("ingest", pipeline="hugging_face")
    found = get("hugging_face")
    assert found["cost"]["run"]
    assert found["integration"] == {"run": None, "newer": None}


def test_coverage_is_from_the_last_run_that_measured_it(results):
    results.coverage(1, lines_total=10)
    given = {"lines_covered": 9, "lines_total": 10, "tests_passed": 5, "tests_failed": 1}
    models = {"models_total": 4, "models_tested": 3, "keys_tested": 2}
    results.coverage(2, **given, **models)
    source = {"started_at": "2027-01-03T00:00:00Z", "actions_url": f"{GITHUB_RUN}2"}
    assert get()["coverage"] == {"run": given | models | source, "newer": None}
    results.run("tests", 3, status="failed")
    route.kept.clear()  # as if a minute had passed
    assert get()["coverage"] == {
        "run": given | models | source,
        "newer": {"started_at": "2027-01-04T00:00:00Z", "actions_url": f"{GITHUB_RUN}3"},
    }


def test_a_first_run_that_measured_nothing_is_not_the_same_as_no_run(results):
    results.run("tests", status="failed")
    coverage = get()["coverage"]
    assert coverage["run"] is None
    assert coverage["newer"]["actions_url"] == f"{GITHUB_RUN}1"


def test_without_the_login_the_page_says_so():
    found = get()
    assert found["problem"] == "The app isn't connected to the saved results."
    assert (found["cost"], found["coverage"], found["integration"]) == (None, None, None)


@pytest.mark.parametrize(
    "url",
    [
        "postgresql://secret-user:secret-pass@127.0.0.1:1/secret-db",  # nothing listens there
        "postgresql://secret-user:secret pass@[bad",
        "secret-pass",
        "sqlite:////secret-folder/none.db",
    ],
)
def test_a_problem_never_shows_or_logs_the_login(monkeypatch, caplog, capfd, url):
    monkeypatch.setenv(URL_VAR, url)
    found = get()
    assert found["problem"] == "The saved results can't be reached right now."
    output = capfd.readouterr()
    text = f"{found}{caplog.text}{output.out}{output.err}"
    assert "secret" not in text and "127.0.0.1" not in text
    assert client.get("/api/pipelines").status_code == 200


@pytest.fixture
def connections(monkeypatch):
    """Notes each time the API connects to the results."""
    opened = []
    connect = database.read_sqlite

    def read(*args):
        opened.append(1)
        time.sleep(0.05)  # so that requests at the same time overlap
        return connect(*args)

    monkeypatch.setattr(database, "read_sqlite", read)
    return opened


def test_results_are_kept_for_a_minute(monkeypatch, results, connections):
    now = time.time()
    monkeypatch.setattr(route.time, "time", lambda: now)
    first = get()
    results.run("ingest")
    now += 59
    assert get() == first
    assert len(connections) == 1
    get("hugging_face")  # each pipeline has its own
    assert len(connections) == 2
    now += 2
    assert get()["cost"]["run"]
    assert len(connections) == 3


def test_a_problem_is_kept_for_ten_seconds(monkeypatch, tmp_path, connections):
    monkeypatch.setenv(URL_VAR, f"sqlite:///{tmp_path}/none.db")
    now = time.time()
    monkeypatch.setattr(route.time, "time", lambda: now)
    problem = get()["problem"]
    now += 9
    assert get()["problem"] == problem == "The saved results can't be reached right now."
    assert len(connections) == 1
    now += 2
    get()
    assert len(connections) == 2


def test_requests_at_the_same_time_share_one_connection(results, connections):
    with ThreadPoolExecutor(8) as pool:
        found = list(pool.map(lambda _: get(), range(8)))
    assert len(connections) == 1
    assert found == [found[0]] * 8


def test_only_known_pipelines_are_kept(results, connections):
    client.get("/api/pipelines/nope/metrics")
    get()
    assert (list(route.kept), len(connections)) == ([NAME], 1)


def test_the_local_app_always_reads_again(monkeypatch, results, connections):
    monkeypatch.setattr(app.state, "runs_allowed", True, raising=False)
    assert get()["cost"]["run"] is None
    results.run("ingest")
    assert get()["cost"]["run"]
    assert (len(connections), route.kept) == (2, {})


def test_a_slow_database_does_not_hold_up_the_page(monkeypatch):
    monkeypatch.setattr(route, "READ_SECONDS", 0.05)
    monkeypatch.setattr(metrics, "read", lambda *_: time.sleep(0.5))
    assert get()["problem"] == "The saved results took too long to load."


@pytest.mark.parametrize(
    ("host", "given", "used"),
    [
        ("host", "", "require"),
        ("host", "?sslmode=disable", "require"),
        ("host", "?sslmode=verify-full", "verify-full"),
        ("a.pooler.supabase.com", "", "verify-full"),
        ("a.pooler.supabase.com", "?sslmode=disable", "verify-full"),
    ],
)
def test_the_connection_is_encrypted_read_only_and_short(monkeypatch, host, given, used):
    asked, settings = {}, {}

    class Stop(Exception):
        pass

    class Connection:
        def set_session(self, **options):
            settings.update(options)
            raise Stop

        def close(self):
            settings["closed"] = True

    def connect(**options):
        asked.update(options)
        return Connection()

    monkeypatch.setattr(psycopg2, "connect", connect)
    monkeypatch.setenv(URL_VAR, f"postgresql://u:p@{host}:6543/postgres{given}")
    get()
    assert (asked["sslmode"], asked["port"]) == (used, "6543")
    assert asked.get("sslrootcert") == (str(SUPABASE_CERTIFICATE) if host != "host" else None)
    assert asked["connect_timeout"] <= 5
    assert settings == {"readonly": True, "closed": True}
