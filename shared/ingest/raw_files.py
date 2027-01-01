"""Keeps the original files, so the data can be parsed again without downloading it."""

from __future__ import annotations

from datetime import UTC, datetime

from shared.clients import storage
from shared.settings import Run


def save_raw(run: Run, filename: str, content: bytes) -> None:
    """Save one file, untouched, in <pipeline>/<env>/ingest/raw/<today>/."""
    if run.limit:
        return  # a limited run only writes to this machine
    folder = f"{run.bucket_url('ingest/raw')}/{datetime.now(UTC):%Y-%m-%d}"
    storage.file_system().pipe_file(f"{folder}/{filename}", content)
