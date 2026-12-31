"""Stand-in for the dbt_utils macros, so SQLFluff can lint without running dbt."""


def generate_surrogate_key(columns: list[str]) -> str:
    return f"md5(concat({', '.join(columns)}))"
