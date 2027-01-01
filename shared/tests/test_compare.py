import re
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import duckdb
import pytest
import sqlglot
from google.api_core.exceptions import NotFound
from google.cloud.bigquery import SchemaField

from shared import compare
from shared import run as command_line
from shared.clients import bigquery

NOW, THEN = "trials__dev", "trials__then"  # earlier versions of the tables are in THEN
HISTORY = re.compile(rf"`{NOW}\.(\w+)` for system_time as of timestamp '[^']+'")


@pytest.fixture
def db(monkeypatch):
    """Stands in for BigQuery: a DuckDB database that runs the same SQL, translated."""
    con = duckdb.connect()
    con.execute(f"create schema {NOW}")
    con.execute(f"create schema {THEN}")
    con.execute("create macro farm_fingerprint(x) as hash(x)::hugeint")

    def columns(sql):
        try:
            described = con.execute(f"describe {sql}").fetchall()
        except duckdb.CatalogException as error:
            raise NotFound("no such table") from error
        return [
            SchemaField(name, kind.removesuffix("[]"), "REPEATED" if kind.endswith("[]") else "")
            for name, kind, *_ in described
        ]

    def query(sql, job_config):
        sql = HISTORY.sub(rf"`{THEN}.\1`", sql)
        translated = sqlglot.transpile(sql, read="bigquery", write="duckdb")
        if job_config.dry_run:
            return SimpleNamespace(schema=columns(translated[0]))
        assert job_config.maximum_bytes_billed == 1024**3
        con.execute("drop table if exists temp.old_rows")
        for statement in translated:
            con.execute(statement)
        names = [column[0] for column in con.description]
        rows = [dict(zip(names, row, strict=True)) for row in con.fetchall()]
        return SimpleNamespace(result=lambda: rows)

    def list_tables(dataset):
        found = con.execute(
            "select table_name, table_type from information_schema.tables where table_schema = ?",
            [dataset],
        ).fetchall()
        kinds = {"BASE TABLE": "TABLE", "VIEW": "VIEW"}
        return [SimpleNamespace(table_id=name, table_type=kinds[kind]) for name, kind in found]

    fake = SimpleNamespace(query=query, list_tables=list_tables)
    monkeypatch.setattr(bigquery, "client", lambda: fake)
    monkeypatch.setattr(compare, "load_dotenv", lambda *args: None)
    monkeypatch.setattr(command_line, "pipeline_names", lambda: ["trials"])
    return con


def tables(db, name, then, now):
    db.execute(f"create table {THEN}.{name} as {then}")
    db.execute(f"create table {NOW}.{name} as {now}")


def since(**ago):
    return (datetime.now(UTC) - timedelta(**ago)).isoformat()


def report(capsys, *options):
    compare.main(["trials", "--since", since(hours=1), *options])
    return capsys.readouterr().out.splitlines()


ROWS = "select * from (values (1, 'a'), (2, 'b'), (3, null)) as t(id, status)"


def test_nothing_changed(db, capsys):
    tables(db, "mrt__trials", ROWS, ROWS)
    assert report(capsys) == ["same     mrt__trials: 3 rows", "1 of 1 tables are the same"]


def test_changed_values_name_their_column(db, capsys):
    tables(db, "mrt__trials", ROWS, ROWS.replace("'b'", "'c'"))
    assert report(capsys)[0] == (
        "CHANGED  mrt__trials: 1 rows only before, 1 only after; different values in status"
    )


def test_an_added_column_does_not_hide_changed_rows(db, capsys):
    now = "select id, status, true as is_open from (values (1, 'a'), (2, 'b')) as t(id, status)"
    tables(db, "mrt__trials", ROWS, now)
    assert report(capsys)[0] == (
        "CHANGED  mrt__trials: column is_open added (BOOLEAN); 3 rows became 2; "
        "1 rows only before, 0 only after; different values in id, status"
    )


def test_removed_retyped_and_reordered_columns(db, capsys):
    then = "select 1 as id, 2 as size, 'a' as status, 'x' as old"
    tables(db, "mrt__trials", then, "select 'a' as status, 1 as id, '2' as size")
    assert report(capsys)[0] == (
        "CHANGED  mrt__trials: column old removed; column size was INTEGER, now VARCHAR; "
        "columns are in another order"
    )


def test_duplicates_are_noticed_even_with_the_same_row_count(db, capsys):
    then = "select * from (values (1), (1), (2)) as t(id)"
    tables(db, "mrt__trials", then, "select * from (values (1), (2), (2)) as t(id)")
    assert report(capsys)[0] == "CHANGED  mrt__trials: different values in id"


def test_json_and_lists_are_compared_as_text(db, capsys):
    then = "select 1 as id, '{\"a\": 1}'::json as extra, [1, 2] as sizes"
    tables(db, "mrt__trials", then, then.replace('"a": 1', '"a": 2'))
    assert report(capsys)[0].endswith("different values in extra")
    column = SchemaField("extra", "JSON")
    assert "to_json_string(`extra`) as `extra`" in compare.compare_sql("`a.b`", "`a.c`", [column])


def test_dlts_ids_and_named_columns_are_ignored(db, capsys):
    then = "select 1 as id, 'x' as _dlt_id, 'x' as _dlt_root_id, 'x' as loaded_by"
    tables(db, "src__trials", then, then.replace("'x'", "'y'"))
    assert report(capsys)[0].endswith("different values in loaded_by")
    assert report(capsys, "--ignore", "loaded_by,other")[0] == "same     src__trials: 1 rows"


def test_only_tables_with_an_earlier_version_are_compared(db, capsys):
    db.execute(f"create table {NOW}.mrt__new as select 1 as id")
    db.execute(f"create table {NOW}._dlt_loads as select 1 as id")
    db.execute(f"create view {NOW}.stg__trials as select 1 as id")
    assert report(capsys) == [
        "NEW      mrt__new: nothing to compare it with. New, or dropped since",
        "0 of 1 tables are the same",
    ]


def test_two_tables_with_different_names(db, capsys):
    db.execute("create schema old_dbt")
    db.execute(f"create table old_dbt.trials as {ROWS}")
    db.execute(f"create table {NOW}.mrt__trials as {ROWS}")
    compare.main(["--tables", f"old_dbt.trials={NOW}.mrt__trials"])
    assert "same     old_dbt.trials -> trials__dev.mrt__trials: 3 rows" in capsys.readouterr().out
    db.execute(f"delete from {NOW}.mrt__trials where id = 1")
    with pytest.raises(SystemExit) as stopped:
        compare.main(["--tables", f"old_dbt.trials={NOW}.mrt__trials"])
    assert stopped.value.code == 1


@pytest.mark.parametrize(
    "options",
    [
        [],
        ["trials"],
        ["--since", since(hours=1)],
        ["nope", "--since", since(hours=1)],
        ["trials", "--since", "yesterday"],
        ["trials", "--since", since(days=8)],
        ["trials", "--since", since(hours=-1)],
        ["trials", "--since", since(hours=1), "--tables", "a.b=c.d"],
        ["--tables", "a=b"],
    ],
)
def test_bad_options_stop_before_logging_in(options, monkeypatch):
    def refuse():
        raise AssertionError("logged in")

    monkeypatch.setattr(bigquery, "client", refuse)
    monkeypatch.setattr(command_line, "pipeline_names", lambda: ["trials"])
    with pytest.raises(SystemExit):
        compare.main(options)


def test_one_query_never_reads_a_table_at_two_points_in_time():
    old = "`a__dev.b` for system_time as of timestamp '2027-01-01T00:00:00+00:00'"
    sql = compare.compare_sql(old, "`a__dev.b`", [SchemaField("id", "INTEGER")])
    first, second = sql.split(";")
    assert "system_time" in first and "system_time" not in second
