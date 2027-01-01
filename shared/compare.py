"""What changed in a pipeline's dev tables: their columns, row counts and values.

uv run python -m shared.compare <pipeline> --since 2027-01-01T15:00   now, against then
uv run python -m shared.compare --tables "old_ds.a=new_ds.b"          one table against another

Never changes a table. Its only writes are temporary tables, which BigQuery removes by itself.
"""

from __future__ import annotations

import argparse
from datetime import UTC, datetime, timedelta

from dotenv import load_dotenv
from google.api_core.exceptions import BadRequest, NotFound
from google.cloud.bigquery import Client, QueryJobConfig, SchemaField

from shared import run as command_line
from shared.clients import bigquery
from shared.settings import ROOT, Run

MAX_BYTES_BILLED = 1024**3  # 1 GiB per table
TIME_TRAVEL = timedelta(days=7)  # how far back BigQuery keeps earlier versions of a table
PREFIXES = ("src__", "mrt__", "snp__")  # stg and int are views, which have no earlier version
IGNORED = {"_dlt_id", "_dlt_load_id", "_dlt_parent_id", "_dlt_root_id"}  # new on every load
AS_TEXT = {"JSON", "RECORD", "STRUCT", "GEOGRAPHY"}  # types that BigQuery can't compare


def describe(client: Client, source: str) -> dict[str, SchemaField] | None:
    """A table's columns, or None if it can't be read. A dry run is free."""
    config = QueryJobConfig(dry_run=True, use_query_cache=False)
    try:
        job = client.query(f"select * from {source}", job_config=config)
    except (NotFound, BadRequest):
        return None
    return {column.name: column for column in job.schema}


def kind(column: SchemaField) -> str:
    return f"{'ARRAY of ' if column.mode == 'REPEATED' else ''}{column.field_type}"


def compare_sql(old: str, new: str, columns: list[SchemaField]) -> str:
    """Count the rows on each side and those with no match, and add up a hash of each column.

    The old rows are copied first, because one query can't read a table at two points in time.
    """
    picked = ", ".join(
        f"to_json_string(`{c.name}`) as `{c.name}`"
        if c.mode == "REPEATED" or c.field_type in AS_TEXT
        else f"`{c.name}`"
        for c in columns
    )

    def totals(side: str) -> str:
        # Each hash is kept small, so that adding them up can't overflow.
        sums = (
            f"sum(mod(farm_fingerprint(to_json_string(`{column.name}`)), 1000000007)) as {side}_{n}"
            for n, column in enumerate(columns)
        )
        return f"select {', '.join([f'count(*) as {side}_rows', *sums])} from {side}_rows"

    return (
        f"create temp table old_rows as select {picked} from {old};\n"
        f"with new_rows as (select {picked} from {new})\n"
        "select *,\n"
        " (select count(*) from (select * from old_rows except distinct select * from new_rows))"
        " as only_in_old,\n"
        " (select count(*) from (select * from new_rows except distinct select * from old_rows))"
        " as only_in_new\n"
        f"from ({totals('old')}) cross join ({totals('new')})"
    )


def column_changes(old: dict[str, SchemaField], new: dict[str, SchemaField]) -> list[str]:
    changes = [f"column {name} added ({kind(new[name])})" for name in new if name not in old]
    changes += [f"column {name} removed" for name in old if name not in new]
    shared = [name for name in old if name in new]
    changes += [
        f"column {name} was {kind(old[name])}, now {kind(new[name])}"
        for name in shared
        if kind(old[name]) != kind(new[name])
    ]
    if shared != [name for name in new if name in old]:
        changes.append("columns are in another order")
    return changes


def compare(client: Client, old: str, new: str, ignored: set[str], label: str) -> bool:
    """Compare one pair, print a line about it, and return whether they're the same."""
    old_columns, new_columns = describe(client, old), describe(client, new)
    if new_columns is None:
        print(f"MISSING  {label}: it can't be read", flush=True)
        return False
    if old_columns is None:
        print(f"NEW      {label}: nothing to compare it with. New, or dropped since", flush=True)
        return False
    for columns in (old_columns, new_columns):
        for name in ignored & columns.keys():
            del columns[name]

    changes = column_changes(old_columns, new_columns)
    # A column that changed type can't be compared, and is already in the list.
    both = [
        column
        for name, column in new_columns.items()
        if name in old_columns and kind(old_columns[name]) == kind(column)
    ]
    if not both:
        print(f"CHANGED  {label}: {'; '.join([*changes, 'nothing else to compare'])}", flush=True)
        return False
    config = QueryJobConfig(maximum_bytes_billed=MAX_BYTES_BILLED)
    [found] = client.query(compare_sql(old, new, both), job_config=config).result()
    if found["old_rows"] != found["new_rows"]:
        changes.append(f"{found['old_rows']:,} rows became {found['new_rows']:,}")
    if found["only_in_old"] or found["only_in_new"]:
        changes.append(
            f"{found['only_in_old']:,} rows only before, {found['only_in_new']:,} only after"
        )
    values = [c.name for n, c in enumerate(both) if found[f"old_{n}"] != found[f"new_{n}"]]
    if values:
        changes.append(f"different values in {', '.join(values)}")
    if changes:
        print(f"CHANGED  {label}: {'; '.join(changes)}", flush=True)
        return False
    print(f"same     {label}: {found['new_rows']:,} rows", flush=True)
    return True


def moment(text: str) -> datetime:
    """A time in the last 7 days. Without a time zone, it's this machine's."""
    try:
        time = datetime.fromisoformat(text).astimezone(UTC)
    except ValueError:
        raise argparse.ArgumentTypeError(f"{text!r} isn't a time like 2027-01-01T15:00") from None
    if not datetime.now(UTC) - TIME_TRAVEL < time < datetime.now(UTC):
        raise argparse.ArgumentTypeError(f"{text} isn't in the last {TIME_TRAVEL.days} days")
    return time


def earlier_versions(client: Client, run: Run, since: datetime) -> dict[str, tuple[str, str]]:
    """Each table in the pipeline's dataset, as it was and as it is."""
    names = sorted(
        table.table_id
        for table in client.list_tables(run.dataset)
        if table.table_type == "TABLE" and table.table_id.startswith(PREFIXES)
    )
    then = f"for system_time as of timestamp '{since.isoformat()}'"
    return {name: (f"`{run.dataset}.{name}` {then}", f"`{run.dataset}.{name}`") for name in names}


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m shared.compare")
    parser.add_argument("name", nargs="?", help="a folder in pipelines/")
    parser.add_argument("--since", type=moment, help="compare with this time, up to 7 days ago")
    parser.add_argument("--tables", default="", help='pairs to compare instead: "old=new old=new"')
    parser.add_argument("--ignore", default="", help="more columns to leave out: a,b")
    args = parser.parse_args(argv)

    pairs = [pair.split("=") for pair in args.tables.split()]
    if any(len(pair) != 2 or any(name.count(".") != 1 for name in pair) for pair in pairs):
        parser.error("write each pair as <old dataset>.<table>=<new dataset>.<table>")
    if bool(pairs) == bool(args.name) or bool(args.name) != bool(args.since):
        parser.error("give a pipeline and a time (name= since=), or pairs of tables (tables=)")
    names = command_line.pipeline_names()
    if args.name and args.name not in names:
        parser.error(f"no pipeline called {args.name!r}. Choose from: {', '.join(names)}")
    load_dotenv(ROOT / ".env")

    client = bigquery.client()
    if args.name:
        chosen = earlier_versions(client, Run(args.name), args.since)
    else:
        chosen = {f"{old} -> {new}": (f"`{old}`", f"`{new}`") for old, new in pairs}
    if not chosen:
        raise SystemExit(f"{Run(args.name).dataset} has no tables to compare")
    ignored = IGNORED | set(args.ignore.replace(",", " ").split())
    same = sum(compare(client, *pair, ignored, label) for label, pair in chosen.items())
    print(f"{same} of {len(chosen)} tables are the same")
    if pairs and same < len(chosen):  # a moved table should be identical, but a change is expected
        raise SystemExit(1)


if __name__ == "__main__":
    main()
