import csv
from datetime import date
from types import SimpleNamespace

import dlt
import pytest

from pipelines import common, exports
from pipelines.clinicaltrials_gov import export as trials
from pipelines.hugging_face import export as summary


@pytest.fixture
def mart(monkeypatch):
    """A stand-in for BigQuery that holds one mart and records every query."""

    class Client:
        rows, queries = [], []

        def query(self, sql, job_config, job_retry):
            self.queries.append((sql, job_config.to_api_repr(), job_retry))
            since = {p.name: p.value for p in job_config.query_parameters}.get("last_load_id", "")
            found = [row for row in self.rows if row.get("dlt_load_id", "1") > since]
            return SimpleNamespace(result=lambda job_retry: found, total_bytes_billed=10 * 1024**2)

    client = Client()
    client.queries = []
    monkeypatch.setattr(exports, "bigquery_client", lambda: client)
    return client


@pytest.fixture
def supabase(tmp_path, monkeypatch):
    """A DuckDB file in place of Supabase. Like a clean machine, each run restores saved state."""

    def build(run):
        build.last = exports.restore(
            dlt.pipeline(
                run.export_name,
                destination=dlt.destinations.duckdb(
                    str(tmp_path / "supabase.duckdb"), replace_strategy="insert-from-staging"
                ),
                dataset_name=run.dataset,
                pipelines_dir=str(tmp_path / "state"),
            )
        )
        return build.last

    def rows():
        with build.last.sql_client() as client:
            return client.execute_sql("select nct_id, overall_status from trials order by 1")

    monkeypatch.setattr(exports, "postgres_pipeline", build)
    monkeypatch.setattr(exports, "database_bytes", lambda pipeline: 30 * 1024**2)
    return rows


@pytest.fixture
def bucket(tmp_path, monkeypatch):
    """A local folder in place of the bucket."""
    monkeypatch.setattr(common, "google_credentials", lambda: None)
    monkeypatch.setattr(common, "dlt_credentials", lambda credentials: None)
    monkeypatch.setattr(
        common.Run,
        "bucket_url",
        lambda run, folder: f"file://{tmp_path}/bucket/{run.name}/{run.env}/{folder}",
    )
    monkeypatch.setenv("DLT_DATA_DIR", str(tmp_path / "dlt"))
    return tmp_path / "bucket"


def trial(nct_id, status, load):
    row = dict.fromkeys(trials.COLUMNS)
    return row | {
        "nct_id": nct_id,
        "overall_status": status,
        "start_date": date(2026, 1, 1),
        "dlt_load_id": load,
    }


def test_only_changed_trials_are_sent(mart, supabase):
    run = common.Run(trials.NAME)
    mart.rows = [trial("NCT1", "RECRUITING", "100.1"), trial("NCT2", "RECRUITING", "100.1")]
    trials.run(run)
    mart.rows = [trial("NCT1", "RECRUITING", "100.1"), trial("NCT2", "COMPLETED", "200.1")]
    trials.run(run)
    assert supabase() == [("NCT1", "RECRUITING"), ("NCT2", "COMPLETED")]

    since = [q[1]["query"]["queryParameters"][0]["parameterValue"]["value"] for q in mart.queries]
    assert since == ["0", "100.1"]


def test_a_run_with_no_changes_keeps_every_row(mart, supabase):
    mart.rows = [trial("NCT1", "RECRUITING", "100.1")]
    for _ in range(3):
        trials.run(common.Run(trials.NAME))
    assert supabase() == [("NCT1", "RECRUITING")]


def test_full_removes_old_trials_and_resets_the_bookmark(mart, supabase):
    run = common.Run(trials.NAME)
    mart.rows = [trial("NCT1", "RECRUITING", "300.1"), trial("NCT2", "RECRUITING", "300.1")]
    trials.run(run)
    mart.rows = [trial("NCT1", "COMPLETED", "200.1")]  # a lower load ID than the bookmark
    trials.run(common.Run(trials.NAME, full=True))
    assert supabase() == [("NCT1", "COMPLETED")]

    mart.rows.append(trial("NCT3", "RECRUITING", "250.1"))
    trials.run(run)
    assert supabase() == [("NCT1", "COMPLETED"), ("NCT3", "RECRUITING")]


@pytest.mark.parametrize("full", [True, False])
def test_an_empty_trials_mart_fails_and_changes_nothing(mart, supabase, full):
    if full:
        mart.rows = [trial("NCT1", "RECRUITING", "100.1")]
        trials.run(common.Run(trials.NAME))
        mart.rows = []
    with pytest.raises(Exception, match="trials mart is empty"):
        trials.run(common.Run(trials.NAME, full=full))
    if full:
        assert supabase() == [("NCT1", "RECRUITING")]


def test_a_failed_export_does_not_move_the_bookmark(mart, supabase, monkeypatch):
    run = common.Run(trials.NAME)
    mart.rows = [trial("NCT1", "RECRUITING", "100.1")]
    trials.run(run)
    mart.rows = [trial("NCT1", "COMPLETED", "200.1")]
    with monkeypatch.context() as patch:

        def fail(*args, **kwargs):
            raise RuntimeError("connection lost")

        patch.setattr(dlt.Pipeline, "load", fail)
        with pytest.raises(RuntimeError, match="connection lost"):
            trials.run(run)
    trials.run(run)
    assert supabase() == [("NCT1", "COMPLETED")]


def test_fails_when_supabase_is_nearly_full(mart, supabase, monkeypatch):
    mart.rows = [trial("NCT1", "RECRUITING", "100.1")]
    monkeypatch.setattr(exports, "database_bytes", lambda pipeline: 401 * 1024**2)
    with pytest.raises(RuntimeError, match="401 MB"):
        trials.run(common.Run(trials.NAME))


@pytest.mark.parametrize(
    "url",
    ["postgresql://someone:hunter2@127.0.0.1:1/postgres", "hunter2", "mysql://a:hunter2@b/c"],
)
def test_connection_errors_hide_the_connection_string(url):
    with pytest.raises(SystemExit) as error:
        exports.supabase_credentials(url)
    assert "SUPABASE_DB_URL" in str(error.value)
    assert "hunter2" not in str(error.value) and "someone" not in str(error.value)
    assert error.value.__context__ is None  # nothing else is printed with it


def repos(*counts):
    return [
        {
            "repo_summary_key": f"k{i}",
            "repo_type": "model",
            "task": None,
            "repo_count": n,
            "downloads": 1,
            "likes": 1,
        }
        for i, n in enumerate(counts)
    ]


def test_csv_is_one_file_replaced_on_each_run(mart, bucket):
    for counts in ([5, 6, 7], [8, 9]):
        mart.rows = repos(*counts)
        summary.run(common.Run(summary.NAME))
    folder = bucket / "hugging_face/dev/export/repo_summary"
    assert [path.name for path in folder.iterdir()] == ["latest.csv"]
    with open(folder / "latest.csv") as file:  # readable, so not compressed
        rows = list(csv.DictReader(file))
    assert [row["repo_count"] for row in rows] == ["8", "9"]
    assert list(rows[0])[: len(summary.COLUMNS)] == list(summary.COLUMNS)


@pytest.mark.parametrize(("rows", "problem"), [(0, "empty"), (4, "over 3 rows")])
def test_a_bad_summary_leaves_the_last_csv(mart, bucket, monkeypatch, rows, problem):
    monkeypatch.setattr(summary, "MAX_ROWS", 3)
    mart.rows = repos(5)
    summary.run(common.Run(summary.NAME))
    file = bucket / "hugging_face/dev/export/repo_summary/latest.csv"
    before = file.read_text()
    mart.rows = repos(*range(rows))
    with pytest.raises(Exception, match=problem):
        summary.run(common.Run(summary.NAME))
    assert file.read_text() == before


def test_each_export_is_one_capped_query(mart, supabase, bucket):
    mart.rows = [trial("NCT1", "RECRUITING", "100.1")]
    trials.run(common.Run(trials.NAME))
    mart.rows = repos(5)
    summary.run(common.Run(summary.NAME))
    assert len(mart.queries) == 2
    for sql, config, job_retry in mart.queries:
        assert config["query"]["maximumBytesBilled"] == str(1024**3)
        assert job_retry is None
        assert "*" not in sql
        assert "_dbt_dev." in sql


@pytest.mark.parametrize("args", [["--env", "prod"], ["--limit", "1"]])
def test_export_command_refuses(args):
    with pytest.raises(SystemExit):
        common.main("trials", lambda run: pytest.fail("it ran"), args, export=True)
