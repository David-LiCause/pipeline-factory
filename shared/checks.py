"""Data checks used by every pipeline."""

from __future__ import annotations

from collections.abc import Mapping


def check_min_rows(counts: Mapping[str, int], min_rows: Mapping[str, int]) -> None:
    """Stop if a table has fewer rows than its minimum. A table that got no rows counts as 0."""
    short = [
        f"{table} has {counts.get(table, 0):,} rows, fewer than the minimum of {minimum:,}"
        for table, minimum in min_rows.items()
        if counts.get(table, 0) < minimum
    ]
    if short:
        raise ValueError(f"Nothing was loaded. {'. '.join(short)}")
