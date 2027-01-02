"""Saving results, into a local copy of the real tables."""

import os
import re
import socket
import time
from contextlib import nullcontext
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import duckdb
import psycopg2
import pytest

from shared import dbt, metrics, results
from shared import run as command_line
from shared.clients import bigquery
from shared.encryption import SUPABASE_CERTIFICATE
from shared.settings import ROOT, Run

LOGIN = "postgresql://writer:hunter2@db.example.com:5432/postgres"
TIB = 1024**4
GITHUB = {
    "GITHUB_ACTIONS": "true",
    "GITHUB_REF": "refs/heads/main",
    "GITHUB_REF_NAME": "main",
    "GITHUB_SHA": "abc123",
    "GITHUB_RUN_ID": "77",
    "GITHUB_RUN_ATTEMPT": "1",
    "GITHUB_SERVER_URL": "https://github.com",
    "GITHUB_REPOSITORY": "owner/repo",
}
HIDDEN = ("hunter2", "writer", "db.example.com", "Traceback")


@pytest.fixture
def on_github(monkeypatch):
    for name, value in GITHUB.items():
        monkeypatch.setenv(name, value)
    monkeypatch.setenv(results.LOGIN, LOGIN)


@pytest.fixture
def database(monkeypatch):
    """Stands in for Supabase, with the tables that the real migration makes. Query it with this."""
    db = duckdb.connect()
    db.execute("set timezone = 'UTC'; create schema metrics")
    for migration in sorted((ROOT / "apps/supabase/migrations").glob("*.sql")):
        for table in re.findall(r"create table .+?\n\);", migration.read_text(), re.DOTALL):
            db.execute(table)

    def execute(sql, row):
        db.execute(re.sub(r"%\((\w+)\)s", r"$\1", sql), row)

    class Connection:
        """As in psycopg2, `with` saves everything in it, or nothing."""

        def __enter__(self):
            db.begin()

        def __exit__(self, problem, *args):
            db.rollback() if problem else db.commit()

        def cursor(self):
            return nullcontext(SimpleNamespace(execute=execute))

        def close(self):
            pass

    def connect(**options):
        query.options = options
        return Connection()

    def query(sql):
        return db.execute(sql).fetchall()

    monkeypatch.setattr(psycopg2, "connect", connect)
    return query


@pytest.fixture
def pipeline(tmp_path, monkeypatch):
    """A made-up pipeline called demo, with three steps that each bill a different amount."""
    for file in ("__init__.py", "ingest/__init__.py", "transform/dbt_project.yml"):
        (tmp_path / "demo" / file).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / "demo" / file).touch()
    (tmp_path / "demo/export").mkdir()
    (tmp_path / "demo/export/__init__.py").touch()
    monkeypatch.setattr(command_line, "PIPELINES", tmp_path)
    fake = SimpleNamespace(jobs=[], fail=None, saw_login=False)

    def step(name, size):
        def work(run):
            fake.saw_login |= results.LOGIN in os.environ
            query = f"select * from {run.dataset}.a"
            job = SimpleNamespace(query=query, total_bytes_billed=size, job_type="query")
            fake.jobs.append((datetime.now(UTC), job))
            if fake.fail and fake.fail[0] == name:
                raise fake.fail[1]

        return work

    def list_jobs(min_creation_time, max_creation_time):
        return [job for at, job in fake.jobs if min_creation_time <= at <= max_creation_time]

    monkeypatch.setattr(dbt, "run", step("transform", TIB // 2))
    modules = {
        "pipelines.demo.ingest": SimpleNamespace(run=step("ingest", TIB)),
        "pipelines.demo.export": SimpleNamespace(run=step("export", 0)),
    }
    monkeypatch.setattr(command_line, "importlib", SimpleNamespace(import_module=modules.get))
    monkeypatch.setattr(bigquery, "client", lambda: SimpleNamespace(list_jobs=list_jobs))
    return fake


def refuse_connection(message):
    def connect(**options):
        raise psycopg2.OperationalError(message)

    return connect


def test_each_step_is_saved_with_its_own_cost(on_github, database, pipeline):
    command_line.main(["pipeline", "demo", "--full"])
    assert database(
        "select id, pipeline, type, env, branch, commit_sha, status, full_run, bytes_billed,"
        " cost_usd, actions_url from metrics.runs order by started_at"
    ) == [
        (
            f"77-1-demo-{step}",
            *("demo", step, "dev", "main", "abc123", "passed", True, size, cost),
            "https://github.com/owner/repo/actions/runs/77",
        )
        for step, size, cost in [
            ("ingest", TIB, 6.25),
            ("transform", TIB // 2, 3.125),
            ("export", 0, 0),
        ]
    ]
    assert database("select count(*) from metrics.runs where duration_seconds >= 0") == [(3,)]
    assert not pipeline.saw_login


def test_a_prd_run_and_a_normal_run_are_saved_as_such(on_github, database, pipeline):
    command_line.main(["ingest", "demo", "--env", "prd"])
    assert database("select env, full_run, bytes_billed from metrics.runs") == [("prd", False, TIB)]


@pytest.mark.parametrize("error", [RuntimeError("bad row"), SystemExit("dbt build failed")])
def test_a_failed_step_is_saved_and_its_error_is_unchanged(on_github, database, pipeline, error):
    pipeline.fail = ("transform", error)
    with pytest.raises(type(error)) as raised:
        command_line.main(["pipeline", "demo"])
    assert raised.value is error
    assert error.__context__ is None
    assert database("select type, status, bytes_billed from metrics.runs order by started_at") == [
        ("ingest", "passed", TIB),
        ("transform", "failed", TIB // 2),
    ]


def test_saving_a_run_again_updates_it(on_github, database, pipeline):
    command_line.main(["ingest", "demo"])
    pipeline.jobs.clear()
    started = datetime.now(UTC)
    for passed in (True, False):
        results.save_step(
            LOGIN, "ingest", Run("demo"), passed=passed, started=started, seconds=passed
        )
    assert database("select id, status, bytes_billed, duration_seconds from metrics.runs") == [
        ("77-1-demo-ingest", "failed", 0, 0)
    ]


def test_a_rerun_in_github_is_kept_next_to_the_first_try(
    on_github, database, pipeline, monkeypatch
):
    command_line.main(["ingest", "demo"])
    monkeypatch.setenv("GITHUB_RUN_ATTEMPT", "2")
    monkeypatch.setenv(results.LOGIN, LOGIN)
    command_line.main(["ingest", "demo"])
    assert database("select count(*), count(distinct actions_url) from metrics.runs") == [(2, 1)]


def test_nothing_is_looked_up_or_saved_without_the_login(pipeline, monkeypatch, capsys):
    def refuse(*args, **options):
        raise AssertionError("this should not be used")

    monkeypatch.setattr(results, "within", refuse)
    command_line.main(["pipeline", "demo"])
    assert "Warning" not in capsys.readouterr().out


def test_a_limited_run_is_not_saved(on_github, database, pipeline):
    command_line.main(["ingest", "demo", "--limit", "1"])
    assert database("select * from metrics.runs") == []


@pytest.mark.parametrize("fail", [False, True])
def test_a_refused_login_only_warns_and_shows_no_secrets(
    on_github, pipeline, monkeypatch, capfd, fail
):
    message = f'password authentication failed for user "writer" ({LOGIN})'
    monkeypatch.setattr(psycopg2, "connect", refuse_connection(message))
    pipeline.fail = ("ingest", SystemExit("the step's own error")) if fail else None
    with pytest.raises(SystemExit, match="the step's own error") if fail else nullcontext():
        command_line.main(["ingest", "demo"])
    shown = "".join(capfd.readouterr())
    assert "Warning: Could not save the result of ingest (OperationalError)" in shown
    assert not [text for text in HIDDEN if text in shown]


def test_an_unreachable_database_only_warns(on_github, pipeline, monkeypatch, capfd):
    with socket.socket() as unused:  # a real connection, to a port where nothing listens
        unused.bind(("127.0.0.1", 0))
        login = f"postgresql://writer:hunter2@127.0.0.1:{unused.getsockname()[1]}/postgres"
        monkeypatch.setenv(results.LOGIN, login)
        command_line.main(["ingest", "demo"])
    shown = "".join(capfd.readouterr())
    assert "(OperationalError)" in shown
    assert not [text for text in HIDDEN if text in shown]


def test_a_malformed_login_only_warns(on_github, pipeline, monkeypatch, capfd):
    monkeypatch.setenv(results.LOGIN, "hunter2 is not a connection string")
    command_line.main(["ingest", "demo"])
    shown = "".join(capfd.readouterr())
    assert "Could not save the result of ingest (ProgrammingError)" in shown
    assert "hunter2" not in shown


def test_a_database_that_never_answers_does_not_hold_up_the_run(
    on_github, pipeline, monkeypatch, capsys
):
    monkeypatch.setattr(results, "SAVE_LIMIT", 0.1)
    monkeypatch.setattr(psycopg2, "connect", lambda **options: time.sleep(5))
    clock = time.monotonic()
    command_line.main(["ingest", "demo"])
    assert time.monotonic() - clock < 3
    assert "took over 0.1 seconds" in capsys.readouterr().out


def test_a_cost_that_cannot_be_looked_up_is_left_empty(
    on_github, database, pipeline, monkeypatch, capsys
):
    def client():
        raise SystemExit("GCP_PROJECT_ID is not set")

    monkeypatch.setattr(bigquery, "client", client)
    command_line.main(["ingest", "demo"])
    assert "Could not look up what ingest cost (SystemExit)" in capsys.readouterr().out
    assert database("select status, bytes_billed, cost_usd from metrics.runs") == [
        ("passed", None, None)
    ]


def test_the_connection_is_always_encrypted_and_never_waits_long(on_github, database, pipeline):
    command_line.main(["ingest", "demo"])
    options = database.options
    assert (options["sslmode"], options["connect_timeout"]) == ("require", results.CONNECT_LIMIT)


def test_supabase_has_to_prove_who_it_is(on_github, database, pipeline, monkeypatch):
    url = "postgresql://writer:hunter2@a.pooler.supabase.com/postgres?sslmode=disable"
    monkeypatch.setenv(results.LOGIN, url)
    command_line.main(["ingest", "demo"])
    assert database.options["sslmode"] == "verify-full"
    assert database.options["sslrootcert"] == str(SUPABASE_CERTIFICATE)


@pytest.fixture
def measured(monkeypatch):
    """Skips running tests and dbt, which test_metrics.py does."""
    tests = metrics.Tests(lines_covered=90, lines_total=100, passed=12, failed=0)
    fake = SimpleNamespace(tests=tests)
    monkeypatch.setattr(metrics, "load_dotenv", lambda *args: None)
    monkeypatch.setattr(metrics, "run_tests", lambda tests, code: fake.tests)
    monkeypatch.setattr(metrics, "count_models", lambda name: metrics.Models(7, 6, 5))
    return fake


COVERAGE = (
    "select r.pipeline, r.type, r.env, r.status, r.actions_url is not null, c.* exclude (run_id)"
    " from metrics.runs r left join metrics.coverage c on c.run_id = r.id order by r.pipeline"
)


def test_coverage_is_saved_for_every_pipeline_with_code(
    on_github, database, pipeline, measured, capsys
):
    only_ingest = command_line.PIPELINES / "loads/ingest"
    only_ingest.mkdir(parents=True)
    (only_ingest / "__init__.py").touch()
    (command_line.PIPELINES / "loads/__init__.py").touch()
    (command_line.PIPELINES / "empty").mkdir()
    (command_line.PIPELINES / "empty/__init__.py").touch()
    metrics.main(["--save"])
    assert database(COVERAGE) == [
        ("demo", "tests", None, "passed", True, 90, 100, 12, 0, 7, 6, 5),
        ("loads", "tests", None, "passed", True, 90, 100, 12, 0, None, None, None),
    ]
    assert "empty: no code yet" in capsys.readouterr().out


def test_failed_tests_are_saved_and_fail_the_command(on_github, database, pipeline, measured):
    measured.tests = metrics.Tests(50, 100, 11, 1, problem="The tests in demo failed")
    with pytest.raises(SystemExit):
        metrics.main(["--save", "demo"])
    assert database(COVERAGE)[0][:9] == ("demo", "tests", None, "failed", True, 50, 100, 11, 1)


def test_tests_that_cannot_run_are_saved_as_failed(
    on_github, database, pipeline, measured, monkeypatch
):
    def crash(tests, code):
        raise SystemExit("The tests did not start")

    monkeypatch.setattr(metrics, "run_tests", crash)
    with pytest.raises(SystemExit):
        metrics.main(["--save"])
    assert database("select status from metrics.runs") == [("failed",)]
    assert database("select * from metrics.coverage") == []


def test_saving_coverage_again_updates_it(on_github, database, pipeline, measured, monkeypatch):
    metrics.main(["--save"])
    measured.tests = metrics.Tests(95, 100, 13, 0)
    monkeypatch.setenv(results.LOGIN, LOGIN)
    metrics.main(["--save"])
    assert database("select lines_covered, tests_passed from metrics.coverage") == [(95, 13)]


def test_the_save_command_fails_if_nothing_can_be_saved(
    on_github, pipeline, measured, monkeypatch, capfd
):
    monkeypatch.setattr(psycopg2, "connect", refuse_connection(LOGIN))
    with pytest.raises(SystemExit):
        metrics.main(["--save"])
    monkeypatch.delenv(results.LOGIN, raising=False)
    with pytest.raises(SystemExit, match="is not set"):
        metrics.main(["--save"])
    shown = "".join(capfd.readouterr())
    assert "could not save its test coverage (OperationalError)" in shown
    assert not [text for text in HIDDEN if text in shown]


def test_a_query_outside_the_run_is_not_counted(on_github, database, pipeline):
    job = SimpleNamespace(query="select 1 from demo__dev.a", total_bytes_billed=5, job_type="query")
    pipeline.jobs.append((datetime.now(UTC) - timedelta(minutes=5), job))
    command_line.main(["ingest", "demo"])
    assert database("select bytes_billed from metrics.runs") == [(TIB,)]
