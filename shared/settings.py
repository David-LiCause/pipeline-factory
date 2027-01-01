"""The names and limits of one run, and the block on writing to prd."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).parent.parent
LOCAL_DIR = ROOT / ".local"
REGION = "us-central1"  # must match the bucket, or loads from it fail
DEV_EXPIRY_DAYS = 30


@dataclass(frozen=True)
class Run:
    """One run of one pipeline. Dev and prd differ only in the names derived here."""

    name: str
    env: str = "dev"
    full: bool = False
    limit: int | None = None

    @property
    def dataset(self) -> str:
        """The BigQuery dataset for everything in this pipeline: src__, stg__, int__ and mrt__."""
        return f"{self.name}__{self.env}"

    @property
    def pipeline_name(self) -> str:
        # dlt keeps saved state per pipeline name, so dev, prd and limited runs never mix.
        return f"{self.name}__{'limit' if self.limit else self.env}"

    @property
    def export_name(self) -> str:
        """The dlt pipeline name for exports, so their saved state never mixes with a load's."""
        return f"{self.name}__export__{self.env}"

    def bucket_url(self, folder: str) -> str:
        """A folder in the bucket, such as "ingest/raw" for original files."""
        return f"gs://{setting('GCP_BUCKET')}/{self.name}/{self.env}/{folder}".rstrip("/")


def setting(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        raise SystemExit(f"{name} is not set. Copy .env.example to .env and fill it in.")
    return value


def check_prd_allowed() -> None:
    """Only GitHub Actions running on main may write to prd."""
    on_main = os.environ.get("GITHUB_REF") == "refs/heads/main"
    if os.environ.get("GITHUB_ACTIONS") != "true" or not on_main:
        raise SystemExit("Refusing to use prd: only GitHub Actions on main can do that.")
