import dlt
import pytest
from dlt.destinations.exceptions import DatabaseUndefinedRelation

from shared.clients import bigquery, google, storage
from shared.ingest import raw_files, runner
from shared.settings import Run

# Kept from before the no_cloud fixture replaces it.
google_credentials = google.google_credentials


@pytest.fixture
def ingest(local):
    """Load rows into the made-up table src__studies, and get a function that queries it."""

    def go(rows, disposition="replace", table=None, minimum=0, **options):
        run = Run("trials", **options)
        studies = dlt.resource(
            rows, name="studies", primary_key="id", write_disposition=disposition, table_name=table
        )
        source = dlt.source(lambda: studies, name="trials")()
        pipeline = runner.build_pipeline(run, via_gcs=False)
        runner.load(pipeline, source, run, min_rows={"src__studies": minimum})
        return local

    return go


def test_tables_and_their_nested_lists_get_the_prefix(ingest, capsys):
    query = ingest([{"id": 1, "conditions": ["a", "b"]}])
    assert query("select count(*) from trials__dev.src__studies") == [(1,)]
    assert query("select count(*) from trials__dev.src__studies__conditions") == [(2,)]
    assert "src__studies: 1 rows" in capsys.readouterr().out
    with pytest.raises(DatabaseUndefinedRelation):
        query("select * from studies")


def test_a_resource_that_picks_its_table_gets_the_prefix(ingest):
    query = ingest([{"id": 1, "kind": "drug"}], table=lambda row: row["kind"])
    assert query("select id from src__drug") == [(1,)]


def test_merging_updates_rows(ingest):
    ingest([{"id": 1, "title": "old"}, {"id": 2, "title": "same"}], "merge")
    query = ingest([{"id": 1, "title": "new"}], "merge")
    assert query("select id, title from src__studies order by id") == [(1, "new"), (2, "same")]


def test_a_type_change_stops_the_load_until_a_full_reload(ingest):
    ingest([{"id": 1, "size": 5}])
    with pytest.raises(Exception, match="data_type"):
        ingest([{"id": 1, "size": "large"}])
    query = ingest([{"id": 1, "size": 6, "added_later": True}])  # new columns are fine
    assert query("select size, added_later from src__studies") == [(6, True)]
    query = ingest([{"id": 1, "size": "large"}], full=True)
    assert query("select size from src__studies") == [("large",)]


def test_a_full_reload_leaves_the_dbt_models_alone(ingest):
    query = ingest([{"id": 1}])
    query("create table mrt__studies as select id from src__studies")
    query("create view stg__studies as select id from trials__dev.src__studies")
    ingest([{"id": 2}], full=True)
    assert query("select id from mrt__studies") == [(1,)]
    assert query("select id from stg__studies") == [(2,)]


@pytest.mark.parametrize("full", [False, True])
@pytest.mark.parametrize("rows", [[], [{"id": 3}]])
def test_a_short_or_empty_load_keeps_the_old_table(ingest, rows, full):
    query = ingest([{"id": 1}, {"id": 2}])
    with pytest.raises(ValueError, match=f"src__studies has {len(rows)} rows, fewer than .* 2"):
        ingest(rows, minimum=2, full=full)
    assert query("select count(*) from src__studies") == [(2,)]
    query = ingest([{"id": 3}, {"id": 4}], minimum=2)  # the failed load isn't picked up again
    assert query("select id from src__studies order by id") == [(3,), (4,)]


def test_a_merge_with_nothing_new_passes(ingest):
    ingest([{"id": 1}], "merge")
    query = ingest([], "merge")
    assert query("select count(*) from src__studies") == [(1,)]


def test_limited_runs_stay_on_this_machine(tmp_path, monkeypatch):
    monkeypatch.setattr(runner, "LOCAL_DIR", tmp_path / "local")
    run = Run("trials", limit=1)
    pipeline = runner.build_pipeline(run, via_gcs=True)  # the no_cloud fixture refuses logins
    source = dlt.source(lambda: dlt.resource([{"id": 1}], name="studies"), name="trials")()
    runner.load(pipeline, source, run, min_rows={"src__studies": 2})  # not checked
    assert [file.name for file in (tmp_path / "local").iterdir()] == ["trials.duckdb"]


def test_bigquery_and_the_bucket_keep_both_underscores(monkeypatch):
    monkeypatch.setenv("GCP_PROJECT_ID", "project")
    monkeypatch.setenv("GCP_BUCKET", "bucket")
    monkeypatch.setenv("CLAUDE_CODE_REMOTE", "true")  # a placeholder login, never used
    monkeypatch.setattr(google, "google_credentials", google_credentials)
    datasets = []
    monkeypatch.setattr(
        bigquery, "ensure_datasets", lambda run, merges: datasets.append((run.dataset, merges))
    )
    monkeypatch.setattr(dlt.Pipeline, "sync_destination", lambda pipeline: None)
    pipeline = runner.build_pipeline(Run("trials"), via_gcs=True, merges=True)
    assert datasets == [("trials__dev", True)]

    schema = dlt.Schema("trials")
    database, files = pipeline._get_destination_clients(schema, "trials")
    assert database.config.normalize_dataset_name(schema) == "trials__dev"
    assert database.config.normalize_staging_dataset_name(schema) == "trials__dev_staging"
    assert files.dataset_path == "bucket/trials/dev/ingest/src/trials__dev/"


def test_original_files_are_saved_by_date(monkeypatch):
    saved = {}

    class Files:
        def pipe_file(self, path, content):
            saved[path] = content

    monkeypatch.setenv("GCP_BUCKET", "bucket")
    monkeypatch.setattr(storage, "file_system", Files)
    raw_files.save_raw(Run("trials", limit=1), "a.zip", b"zip")
    assert saved == {}
    raw_files.save_raw(Run("trials"), "a.zip", b"zip")
    [(path, content)] = saved.items()
    assert content == b"zip"
    folder, date, name = path.rsplit("/", 2)
    assert (folder, name) == ("gs://bucket/trials/dev/ingest/raw", "a.zip")
    assert len(date) == len("2027-01-31")
