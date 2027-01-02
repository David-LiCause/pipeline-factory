"""Fixtures for every pipeline's tests. Tests use fake data, and never touch Google Cloud."""

from types import SimpleNamespace

import dlt
import pytest

from shared import run as command_line
from shared.clients import bigquery, google, supabase
from shared.export import runner as export_runner
from shared.ingest import runner as ingest_runner
from shared.settings import Run


@pytest.fixture(autouse=True)
def no_cloud(tmp_path, monkeypatch):
    """Clear anything that could let a test reach Google Cloud or count as a prd run."""
    monkeypatch.setenv("DLT_DATA_DIR", str(tmp_path / "dlt"))  # not the real saved state
    for name in (
        "CLAUDE_CODE_REMOTE",
        "GITHUB_ACTIONS",
        "GITHUB_REF",
        "HF_TOKEN",
        "GCP_PROJECT_ID",
        "GCP_BUCKET",
        "SUPABASE_DB_URL",
        "METRICS_WRITE_DATABASE_URL",
    ):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(command_line, "load_dotenv", lambda *args: None)
    monkeypatch.setattr(command_line, "RUNS", tmp_path / "runs")

    def refuse():
        raise AssertionError("a test tried to log in to Google Cloud")

    monkeypatch.setattr(google, "google_credentials", refuse)


@pytest.fixture
def local(tmp_path, monkeypatch):
    """Load into one DuckDB file instead of BigQuery, and get a function that queries it.

    Like a clean machine, each run restores saved state.
    """

    def build(run, *, via_gcs, merges=False):
        pipeline = dlt.pipeline(
            run.pipeline_name,
            destination=dlt.destinations.duckdb(
                str(tmp_path / "test.duckdb"), enable_dataset_name_normalization=False
            ),
            dataset_name=run.dataset,
            pipelines_dir=str(tmp_path / "state"),
        ).drop()
        pipeline.sync_destination()
        build.last = pipeline
        return pipeline

    def query(sql):
        with build.last.sql_client() as client:
            return client.execute_sql(sql)

    monkeypatch.setattr(ingest_runner, "build_pipeline", build)
    return query


@pytest.fixture
def mart(monkeypatch):
    """Stands in for BigQuery in an export: set `mart.rows`, and read `mart.queries` afterwards.

    To fake a query with parameters, replace `mart.keep`, which gets a row and the parameters.
    """
    fake = SimpleNamespace(rows=[], queries=[], keep=lambda row, params: True)

    def query(sql, job_config, job_retry):
        fake.queries.append((sql, job_config.to_api_repr(), job_retry))
        params = {p.name: p.value for p in job_config.query_parameters}
        found = [row for row in fake.rows if fake.keep(row, params)]
        return SimpleNamespace(result=lambda job_retry: found, total_bytes_billed=10 * 1024**2)

    fake.query = query
    monkeypatch.setattr(bigquery, "client", lambda: fake)
    return fake


@pytest.fixture
def supabase_db(tmp_path, monkeypatch):
    """Export to one DuckDB file instead of Supabase, and get a function that queries it."""

    def build(run):
        build.last = export_runner.restore(
            dlt.pipeline(
                run.export_name,
                destination=dlt.destinations.duckdb(
                    str(tmp_path / "supabase.duckdb"),
                    replace_strategy="insert-from-staging",
                    enable_dataset_name_normalization=False,
                ),
                dataset_name=run.dataset,
                pipelines_dir=str(tmp_path / "state"),
            )
        )
        return build.last

    def query(sql):
        with build.last.sql_client() as client:
            return client.execute_sql(sql)

    monkeypatch.setattr(export_runner, "postgres_pipeline", build)
    monkeypatch.setattr(supabase, "database_bytes", lambda pipeline: 30 * 1024**2)
    return query


@pytest.fixture
def bucket(tmp_path, monkeypatch):
    """Export to a local folder instead of the bucket, and get its path."""
    monkeypatch.setattr(google, "google_credentials", lambda: None)
    monkeypatch.setattr(google, "dlt_credentials", lambda credentials: None)
    monkeypatch.setattr(
        Run,
        "bucket_url",
        lambda run, folder: f"file://{tmp_path}/bucket/{run.name}/{run.env}/{folder}".rstrip("/"),
    )
    return tmp_path / "bucket"
