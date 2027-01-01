"""The parts every pipeline needs: environments, Google login, and the command line."""

from __future__ import annotations

import argparse
import os
import sys
import time
import warnings
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import dlt
import google.auth
from dlt.common.configuration.specs.gcp_credentials import (
    GcpDefaultCredentials,
    GcpServiceAccountCredentials,
)
from dlt.common.pipeline import LoadInfo
from dlt.extract.source import DltSource
from dotenv import load_dotenv
from google.auth import impersonated_credentials
from google.auth.credentials import Credentials
from google.oauth2.credentials import Credentials as TokenCredentials

# Use the standard Cloud Storage client. The experimental one also reads the bucket's own settings,
# but the service account only has access to the files. Must be set before gcsfs is imported.
os.environ.setdefault("GCSFS_EXPERIMENTAL_ZB_HNS_SUPPORT", "false")

# Only matters when reading large query results, which these pipelines don't do.
warnings.filterwarnings("ignore", message="Cannot create BigQuery Storage client")

SCOPES = ["https://www.googleapis.com/auth/cloud-platform"]
ROOT = Path(__file__).parent.parent
LOCAL_DIR = ROOT / ".local"


@dataclass(frozen=True)
class Run:
    """One run of one pipeline. Dev and prod differ only in the names derived here."""

    name: str
    env: str = "dev"
    full: bool = False
    limit: int | None = None

    @property
    def pipeline_name(self) -> str:
        # dlt keeps saved state per pipeline name, so dev, prod and limited runs never mix.
        return f"{self.name}_{'limit' if self.limit else self.env}"

    @property
    def dataset(self) -> str:
        return self.name if self.env == "prod" else f"{self.name}_dev"

    @property
    def export_name(self) -> str:
        """The dlt pipeline name for exports, so their saved state never mixes with a load's."""
        return f"{self.name}_export_{self.env}"

    @property
    def marts(self) -> str:
        """The dataset dbt builds this pipeline's models in."""
        return f"{self.name}_dbt" if self.env == "prod" else f"{self.name}_dbt_dev"

    def bucket_url(self, folder: str) -> str:
        """Folder in the bucket: "raw" for original files, "staging" for the files dlt loads."""
        return f"gs://{setting('GCP_BUCKET')}/{self.name}/{self.env}/{folder}"


def setting(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        raise SystemExit(f"{name} is not set. Copy .env.example to .env and fill it in.")
    return value


def check_prod_allowed() -> None:
    """Only GitHub Actions running on main may write to prod."""
    on_main = os.environ.get("GITHUB_REF") == "refs/heads/main"
    if os.environ.get("GITHUB_ACTIONS") != "true" or not on_main:
        raise SystemExit("Refusing to use prod: only GitHub Actions on main can do that.")


def in_claude_cloud() -> bool:
    """Whether this is a Claude Code cloud session, where a proxy adds the Google login."""
    on_github = os.environ.get("GITHUB_ACTIONS") == "true"
    return os.environ.get("CLAUDE_CODE_REMOTE") == "true" and not on_github


def google_credentials() -> Credentials:
    """Credentials for the agent service account.

    GitHub Actions is already logged in as it. Locally, your own login is exchanged for
    short-lived access as the service account, so nothing is saved to disk. In a Claude Code
    cloud session, the proxy swaps this placeholder for the real login after requests leave.
    """
    if in_claude_cloud():
        return TokenCredentials("added-by-the-proxy")  # no expiry, so it's never refreshed
    with warnings.catch_warnings():
        # Your own login only signs in as the service account, so its quota doesn't matter.
        warnings.filterwarnings("ignore", message=".*without a quota project.*")
        source, _ = google.auth.default(scopes=SCOPES)
    if os.environ.get("GITHUB_ACTIONS") == "true":
        return source
    return impersonated_credentials.Credentials(
        source_credentials=source,
        target_principal=setting("GCP_SERVICE_ACCOUNT"),
        target_scopes=SCOPES,
    )


def dlt_credentials(credentials: Credentials) -> GcpServiceAccountCredentials:
    """The same login in the form dlt expects. It rejects impersonated logins passed directly."""
    config = GcpServiceAccountCredentials(project_id=setting("GCP_PROJECT_ID"))
    GcpDefaultCredentials.parse_native_representation(config, credentials)
    return config


def gcs_options(credentials: Credentials) -> dict:
    """Options for gcsfs, which opens the bucket."""
    options: dict = {"token": credentials}
    if in_claude_cloud():
        # Unlike Google's own clients, gcsfs ignores HTTPS_PROXY unless told to use it.
        options["session_kwargs"] = {"trust_env": True}
    return options


def build_pipeline(run: Run, *, via_gcs: bool) -> dlt.Pipeline:
    if run.limit:
        # A partial load would replace good tables and move the saved cursor, so keep it local.
        LOCAL_DIR.mkdir(exist_ok=True)
        database = LOCAL_DIR / f"{run.name}.duckdb"
        database.unlink(missing_ok=True)
        return dlt.pipeline(
            run.pipeline_name,
            destination=dlt.destinations.duckdb(str(database)),
            dataset_name=run.dataset,
        ).drop()

    credentials = google_credentials()
    staging = None
    if via_gcs:
        staging = dlt.destinations.filesystem(
            run.bucket_url("staging"),
            credentials=dlt_credentials(credentials),
            # Without this, dlt reads and writes the bucket as you, not as the service account.
            kwargs=gcs_options(credentials),
        )
    pipeline = dlt.pipeline(
        run.pipeline_name,
        destination=dlt.destinations.bigquery(
            credentials=dlt_credentials(credentials), project_id=setting("GCP_PROJECT_ID")
        ),
        staging=staging,
        dataset_name=run.dataset,
    )
    # Always start from the state saved in BigQuery, as a clean machine would. Then a failed run
    # can't leave behind a cursor that has moved past rows that were never loaded.
    pipeline = pipeline.drop()
    pipeline.sync_destination()
    return pipeline


def load(pipeline: dlt.Pipeline, source: DltSource, run: Run) -> LoadInfo:
    """Run the load and print how many rows went into each table."""
    if run.limit:
        source.add_limit(run.limit)
    info = pipeline.run(source, refresh="drop_sources" if run.full else None)
    info.raise_on_failed_jobs()
    counts = pipeline.last_trace.last_normalize_info.row_counts if info.loads_ids else {}
    for table, rows in sorted(counts.items()):
        if not table.startswith("_dlt"):
            print(f"  {table}: {rows:,} rows")
    return info


def main(
    name: str,
    run_pipeline: Callable[[Run], None],
    argv: list[str] | None = None,
    *,
    export: bool = False,
) -> None:
    """The command line shared by every pipeline. Errors propagate, so failures exit non-zero."""
    module = f"pipelines.{name}.export" if export else f"pipelines.{name}"
    parser = argparse.ArgumentParser(prog=f"python -m {module}")
    parser.add_argument("--env", choices=["dev", "prod"], default="dev")
    parser.set_defaults(limit=None)
    if export:
        parser.add_argument("--full", action="store_true", help="send every row again")
    else:
        parser.add_argument(
            "--full", action="store_true", help="drop saved state and reload it all"
        )
        parser.add_argument("--limit", type=int, help="load N pages into a local DuckDB file")
    args = parser.parse_args(argv)

    if args.limit is not None and (args.limit < 1 or args.env == "prod"):
        parser.error("--limit must be at least 1 and only works in dev")
    if args.env == "prod":
        check_prod_allowed()
    load_dotenv(ROOT / ".env")

    run = Run(name, args.env, args.full, args.limit)
    if export:
        print(f"Exporting {name} from {run.env}", flush=True)
    else:
        target = "a local DuckDB file" if run.limit else run.env
        print(f"Loading {name} into {target}", flush=True)
    started = time.monotonic()
    run_pipeline(run)
    print(f"Finished in {time.monotonic() - started:.0f}s", flush=True)
    sys.stdout.flush()
