"""Tests run against saved responses and a local DuckDB database. They never touch Google Cloud."""

import dlt
import pytest

from pipelines import common


@pytest.fixture(autouse=True)
def no_cloud(monkeypatch):
    """Clear anything that could let a test reach Google Cloud or count as a prod run."""
    for name in (
        "CLAUDE_CODE_REMOTE",
        "GITHUB_ACTIONS",
        "GITHUB_REF",
        "HF_TOKEN",
        "GCP_PROJECT_ID",
        "GCP_BUCKET",
    ):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(common, "load_dotenv", lambda *args: None)

    def refuse():
        raise AssertionError("a test tried to log in to Google Cloud")

    monkeypatch.setattr(common, "google_credentials", refuse)


@pytest.fixture
def local(tmp_path, monkeypatch):
    """Send pipelines to one DuckDB file. Like a clean machine, each run restores saved state."""

    def build(run, *, via_gcs):
        pipeline = dlt.pipeline(
            run.pipeline_name,
            destination=dlt.destinations.duckdb(str(tmp_path / "test.duckdb")),
            dataset_name=run.dataset,
            pipelines_dir=str(tmp_path / "state"),
        ).drop()
        pipeline.sync_destination()
        build.last = pipeline
        return pipeline

    def query(sql):
        with build.last.sql_client() as client:
            return client.execute_sql(sql)

    monkeypatch.setattr(common, "build_pipeline", build)
    return query
