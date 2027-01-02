"""Saves what each run cost, and how much of each pipeline is tested, for the web app to show.

The tables are in Supabase, and apps/supabase/migrations/ creates them. Only jobs on main that use
the `metrics` environment on GitHub have the login, so a run on a laptop saves nothing.
"""

from __future__ import annotations

import os
import re
import subprocess
import threading
import uuid
from collections.abc import Callable
from contextlib import closing
from datetime import UTC, datetime

import psycopg2
from psycopg2.extensions import parse_dsn

from shared.clients import bigquery
from shared.encryption import ssl_options
from shared.settings import ROOT, Run

LOGIN = "METRICS_WRITE_DATABASE_URL"
# The longest that saving can hold up a run, in seconds.
LOOKUP_LIMIT = 20
SAVE_LIMIT = 10
CONNECT_LIMIT = 5  # for each address the host has, so SAVE_LIMIT is still needed

# Cost per run only covers BigQuery queries. If pipelines start using Cloud Run, add its cost here,
# and update the notes in .github/pull_request_template.md and standards/docs/testing.md.
PRICE_PER_TIB = 6.25  # USD, BigQuery's list price. The free 1 TiB a month isn't taken off.


class NotSaved(Exception):
    """Says what went wrong, and never holds the login."""


def take_login() -> str:
    """The login, or "" if there's none. Removed from the environment, so no other code gets it."""
    return os.environ.pop(LOGIN, "")


def billed_bytes(run: Run, started: datetime, finished: datetime) -> int:
    """What BigQuery billed for this pipeline's own queries in a time window.

    Lists this login's jobs, because neither dlt nor dbt reports the cost of every query it makes.
    """
    dataset = re.compile(rf"(?<!\w){run.dataset}(_staging)?(?!\w)")
    jobs = bigquery.client().list_jobs(min_creation_time=started, max_creation_time=finished)
    return sum(
        job.total_bytes_billed or 0
        for job in jobs
        if job.job_type == "query" and dataset.search(job.query)
    )


def cost_usd(size: int) -> float:
    return size / 1024**4 * PRICE_PER_TIB


def save_step(
    login: str, step: str, run: Run, *, passed: bool, started: datetime, seconds: float
) -> None:
    """Save one step of a run. A problem here is only a warning, and never fails the run."""
    if not login or run.limit:
        return
    finished, size = datetime.now(UTC), None
    try:
        size = within(LOOKUP_LIMIT, billed_bytes, run, started, finished)
    except Exception as error:
        warn(f"Could not look up what {step} cost", error)
    try:
        row = run_row(
            run.name, step, env=run.env, passed=passed, started=started, seconds=seconds
        ) | {
            "full_run": run.full,
            "bytes_billed": size,
            "cost_usd": None if size is None else cost_usd(size),
        }
        save(login, row)
        print(f"{run.name}: saved the result of {step}", flush=True)
    except Exception as error:
        warn(f"Could not save the result of {step}", error)


def warn(message: str, error: Exception) -> None:
    # Any other error's own text could include the login, so only show what kind it was.
    reason = str(error) if isinstance(error, NotSaved) else type(error).__name__
    print(f"Warning: {message} ({reason}). The run itself is not affected.", flush=True)


def run_row(
    pipeline: str, type: str, *, env: str | None, passed: bool, started: datetime, seconds: float
) -> dict:
    """A row for metrics.runs, except what it cost."""
    return {
        "pipeline": pipeline,
        "type": type,
        "env": env,
        "status": "passed" if passed else "failed",
        "started_at": started,
        "duration_seconds": round(seconds, 2),
        **source(pipeline, type),
    }


def source(pipeline: str, type: str) -> dict:
    """Where this is running. On GitHub, the ID stays the same if a result is saved twice."""
    env = os.environ
    if env.get("GITHUB_ACTIONS") != "true":
        return {
            "id": uuid.uuid4().hex,
            "branch": git("rev-parse", "--abbrev-ref", "HEAD"),
            "commit_sha": git("rev-parse", "HEAD"),
            "actions_url": None,
        }
    run_id = env["GITHUB_RUN_ID"]
    return {
        # "Re-run failed jobs" keeps the run's ID. The attempt keeps both results, as both cost.
        "id": f"{run_id}-{env['GITHUB_RUN_ATTEMPT']}-{pipeline}-{type}",
        "branch": env["GITHUB_REF_NAME"],
        "commit_sha": env["GITHUB_SHA"],
        "actions_url": (
            f"{env['GITHUB_SERVER_URL']}/{env['GITHUB_REPOSITORY']}/actions/runs/{run_id}"
        ),
    }


def git(*args: str) -> str:
    result = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=True)
    return result.stdout.strip()


def save(login: str, run: dict, coverage: dict | None = None) -> None:
    """Add a run, and its coverage if there is any, or update them if they're already there."""
    within(SAVE_LIMIT, write, login, run, coverage)


def write(login: str, run: dict, coverage: dict | None) -> None:
    # Encryption is optional by default, which could send the password in the clear.
    options = {"sslmode": "require", "connect_timeout": CONNECT_LIMIT, **parse_dsn(login)}
    options |= ssl_options(options.get("host"))
    with closing(psycopg2.connect(**options)) as connection:
        with connection, connection.cursor() as cursor:  # both rows are saved, or neither
            cursor.execute(upsert("runs", "id", run), run)
            if coverage:
                row = {"run_id": run["id"], **coverage}
                cursor.execute(upsert("coverage", "run_id", row), row)


def upsert(table: str, key: str, row: dict) -> str:
    columns, values = ", ".join(row), ", ".join(f"%({name})s" for name in row)
    updates = ", ".join(f"{name} = excluded.{name}" for name in row if name != key)
    return (
        f"insert into metrics.{table} ({columns}) values ({values}) "
        f"on conflict ({key}) do update set {updates}"
    )


def within[T](seconds: float, work: Callable[..., T], *args) -> T:
    """Do the work, but give up after this long, because not every wait has its own timeout.

    An error only keeps its type, because its text could include the login.
    """
    outcome = {}

    def target() -> None:
        try:
            outcome["value"] = work(*args)
        except BaseException as error:  # a missing setting raises SystemExit
            outcome["problem"] = type(error).__name__

    # A daemon, so that work still waiting can't stop the program from ending.
    thread = threading.Thread(target=target, daemon=True)
    thread.start()
    thread.join(seconds)
    if "value" in outcome:
        return outcome["value"]
    raise NotSaved(outcome.get("problem", f"took over {seconds} seconds"))
