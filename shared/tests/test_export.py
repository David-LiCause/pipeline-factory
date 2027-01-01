"""No pipeline uses the export code until Hugging Face moves, so these tests are its only check."""

import csv

import dlt
from dlt.destinations.impl.postgres.configuration import PostgresCredentials

from shared.clients import supabase
from shared.export import marts, runner
from shared.settings import Run

RUN = Run("trials")


def send(pipeline, file_format=None, **options):
    """A made-up export of one mart."""

    @dlt.resource(name="trials", primary_key="id", file_format=file_format)
    def trials():
        yield list(marts.read_mart(f"select id, status from `{RUN.dataset}.mrt__trials`"))

    runner.export(pipeline, trials, **options)


def test_supabase_rows_are_updated_then_replaced(mart, supabase_db):
    mart.rows = [{"id": 1, "status": "open"}, {"id": 2, "status": "open"}]
    send(runner.postgres_pipeline(RUN), write_disposition="merge")
    mart.rows = [{"id": 2, "status": "closed"}]
    send(runner.postgres_pipeline(RUN), write_disposition="merge")
    rows = "select id, status from trials__dev.trials order by id"
    assert supabase_db(rows) == [(1, "open"), (2, "closed")]
    send(runner.postgres_pipeline(RUN), write_disposition="replace")
    assert supabase_db(rows) == [(2, "closed")]


def test_supabase_schemas_keep_both_underscores(monkeypatch):
    monkeypatch.setenv("SUPABASE_DB_URL", "postgresql://user:password@localhost/postgres")
    monkeypatch.setattr(supabase, "supabase_credentials", PostgresCredentials)
    monkeypatch.setattr(runner, "restore", lambda pipeline: pipeline)
    pipeline = runner.postgres_pipeline(RUN)
    schema = dlt.Schema("trials")
    config = pipeline._get_destination_clients(schema, "trials")[0].config
    assert config.normalize_dataset_name(schema) == "trials__dev"
    assert config.normalize_staging_dataset_name(schema) == "trials__dev_staging"


def test_csv_is_one_file_replaced_on_each_run(mart, bucket):
    for rows in ([1, 2, 3], [4, 5]):
        mart.rows = [{"id": n, "status": "open"} for n in rows]
        send(runner.csv_pipeline(RUN), file_format="csv", write_disposition="replace")
    folder = bucket / "trials/dev/export/trials"
    assert [path.name for path in folder.iterdir()] == ["latest.csv"]
    with open(folder / "latest.csv") as file:  # readable, so not compressed
        assert [row["id"] for row in csv.DictReader(file)] == ["4", "5"]


def test_each_read_is_one_capped_query(mart):
    mart.rows = [{"id": 1}, {"id": 2}]
    mart.keep = lambda row, params: row["id"] > int(params["last_id"])
    assert list(marts.read_mart("select id from t where id > @last_id", last_id="1")) == [{"id": 2}]
    [(_, config, job_retry)] = mart.queries
    assert config["query"]["maximumBytesBilled"] == str(1024**3)
    assert job_retry is None
