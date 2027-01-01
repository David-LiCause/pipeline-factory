"""Stand-in for the shared macros, so SQLFluff can lint without running dbt."""


def partial_date(column: str) -> str:
    return f"cast({column} as date)"
