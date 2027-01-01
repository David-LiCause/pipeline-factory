"""Checks that tables moved to a new dataset hold exactly the same data as the old ones.

uv run python -m migration.compare_tables                     # the 10 CMS tables
uv run python -m migration.compare_tables old.table=new.table # any others, as <dataset>.<table>

Read-only. Load both from the same source file first, or real changes will look like differences.
"""

from __future__ import annotations

import sys

from dotenv import load_dotenv
from google.cloud.bigquery import Client, QueryJobConfig

from shared.clients import bigquery
from shared.settings import ROOT

MAX_BYTES_BILLED = 1024**3  # 1 GiB per query
IGNORED = ("_dlt_id", "_dlt_load_id")  # dlt makes new ones on every load

NEW = "cms_medicare_ncd__dev"
CMS = {
    f"cms_medicare_ncd_dev.{table}": f"{NEW}.src__{table}"
    for table in ("ncd_trkg", "ncd_trkg_bnft_xref", "ncd_bnft_ctgry_ref", "ncd_pblctn_ref")
}
CMS |= {
    f"cms_medicare_ncd_dbt_dev.stg_cms_medicare_ncd__{model}": f"{NEW}.stg__{model}"
    for model in (
        "determinations",
        "determination_categories",
        "benefit_categories",
        "publications",
    )
}
CMS |= {
    f"cms_medicare_ncd_dbt_dev.{model}": f"{NEW}.mrt__{model}"
    for model in ("coverage_determinations", "coverage_determination_categories")
}


def query(client: Client, sql: str) -> list[dict]:
    config = QueryJobConfig(maximum_bytes_billed=MAX_BYTES_BILLED)
    return [dict(row) for row in client.query(sql, job_config=config).result()]


def columns(client: Client, name: str) -> list[tuple[str, str]]:
    """Column names and types, in order."""
    dataset, table = name.split(".")
    rows = query(
        client,
        f"select column_name, data_type from `{dataset}`.INFORMATION_SCHEMA.COLUMNS"
        f" where table_name = '{table}' order by ordinal_position",
    )
    return [(row["column_name"], row["data_type"]) for row in rows]


def compare_sql(old: str, new: str, ignored: list[str]) -> str:
    """Count the rows in each table, and the rows that only one of them has."""
    picked = f"* except ({', '.join(ignored)})" if ignored else "*"
    old_rows, new_rows = f"select {picked} from `{old}`", f"select {picked} from `{new}`"
    return (
        f"select (select count(*) from `{old}`) as old_rows,"
        f" (select count(*) from `{new}`) as new_rows,"
        f" (select count(*) from ({old_rows} except distinct {new_rows})) as only_in_old,"
        f" (select count(*) from ({new_rows} except distinct {old_rows})) as only_in_new"
    )


def compare(client: Client, old: str, new: str) -> list[str]:
    """Compare one pair, print a line about it, and return what's different."""
    old_columns, new_columns = columns(client, old), columns(client, new)
    missing = [name for name, found in ((old, old_columns), (new, new_columns)) if not found]
    if missing:
        problems = [f"{name} doesn't exist" for name in missing]
    elif old_columns != new_columns:
        # Checked first, because the next query matches columns by position.
        changed = sorted(set(old_columns) ^ set(new_columns))
        problems = [f"columns differ: {changed or 'same names and types, in another order'}"]
    else:
        ignored = [name for name, _ in old_columns if name in IGNORED]
        [found] = query(client, compare_sql(old, new, ignored))
        problems = []
        if found["old_rows"] != found["new_rows"]:
            problems.append(f"{found['old_rows']:,} rows became {found['new_rows']:,}")
        for side in ("only_in_old", "only_in_new"):
            if found[side]:
                problems.append(f"{found[side]:,} rows {side.replace('_', ' ')}")
        if not problems:
            print(f"same       {new}: {found['new_rows']:,} rows", flush=True)
    if problems:
        print(f"DIFFERENT  {new}: {'; '.join(problems)}", flush=True)
    return problems


def main(pairs: list[str]) -> None:
    load_dotenv(ROOT / ".env")
    chosen = dict(pair.split("=") for pair in pairs) or CMS
    client = bigquery.client()
    different = sum(bool(compare(client, old, new)) for old, new in chosen.items())
    print(f"{len(chosen) - different} of {len(chosen)} tables are the same")
    if different:
        raise SystemExit(1)


if __name__ == "__main__":
    main(sys.argv[1:])
