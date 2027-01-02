"""The one command line: runs a step of a pipeline, or all of them in order.

uv run python -m shared.run <ingest|transform|export|pipeline> <name> [--env dev|prd] [--full]
"""

from __future__ import annotations

import argparse
import importlib
import json
import time
from datetime import UTC, datetime
from pathlib import Path

from dotenv import load_dotenv

from shared import dbt, results
from shared.settings import LOCAL_DIR, ROOT, Run, check_prd_allowed

STEPS = ["ingest", "transform", "export"]
PIPELINES = ROOT / "pipelines"
RUNS = LOCAL_DIR / "runs"  # when each step last ran in dev, so shared.metrics can find its cost


def has_step(name: str, step: str) -> bool:
    # Look for the file, because git can leave an empty-looking folder behind.
    file = "dbt_project.yml" if step == "transform" else "__init__.py"
    return (PIPELINES / name / step / file).exists()


def pipeline_names() -> list[str]:
    return sorted(path.name for path in PIPELINES.iterdir() if (path / "__init__.py").exists())


def runs_file(name: str) -> Path:
    return RUNS / f"{name}.json"


def last_runs(name: str) -> dict[str, dict]:
    """When each step last ran in dev on this machine. A step whose last run failed isn't there."""
    file = runs_file(name)
    return json.loads(file.read_text()) if file.exists() else {}


def save_run(step: str, run: Run, started: datetime | None) -> None:
    """Record a finished dev run, or forget the last one if `started` is None."""
    if run.env != "dev" or run.limit:
        return
    record = last_runs(run.name)
    record.pop(step, None)
    if started:
        finished = datetime.now(UTC)
        record[step] = {
            "started": started.isoformat(),
            "finished": finished.isoformat(),
            "full": run.full,
        }
    RUNS.mkdir(parents=True, exist_ok=True)
    runs_file(run.name).write_text(json.dumps(record, indent=2))


def run_step(step: str, run: Run, login: str = "") -> None:
    """Errors propagate, so a failure exits non-zero and later steps don't run.

    With the login for the metrics database, the step's result is saved there, even if it fails.
    """
    target = "a local DuckDB file" if run.limit else run.env
    print(f"{run.name}: {step} in {target}", flush=True)
    save_run(step, run, None)
    clock, started = time.monotonic(), datetime.now(UTC)
    passed = False
    try:
        if step == "transform":
            dbt.run(run)
        else:
            importlib.import_module(f"pipelines.{run.name}.{step}").run(run)
        passed = True
        print(f"{run.name}: {step} finished in {time.monotonic() - clock:.0f}s", flush=True)
        save_run(step, run, started)
    finally:
        seconds = time.monotonic() - clock
        results.save_step(login, step, run, passed=passed, started=started, seconds=seconds)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m shared.run")
    parser.add_argument("step", choices=[*STEPS, "pipeline"], help="pipeline runs them all")
    parser.add_argument("name", help="a folder in pipelines/")
    parser.add_argument("--env", choices=["dev", "prd"], default="dev")
    parser.add_argument("--full", action="store_true", help="drop saved state and redo it all")
    parser.add_argument("--limit", type=int, help="ingest N pages into a local DuckDB file")
    args = parser.parse_args(argv)

    # Checked before the name is used to import anything.
    names = pipeline_names()
    if args.name not in names:
        parser.error(f"no pipeline called {args.name!r}. Choose from: {', '.join(names)}")
    if args.step == "pipeline":
        steps = [step for step in STEPS if step != "export" or has_step(args.name, step)]
    else:
        steps = [args.step]
    for step in steps:
        if not has_step(args.name, step):
            parser.error(f"pipelines/{args.name}/ has no {step} step")
    if args.limit is not None and (args.limit < 1 or args.env != "dev" or args.step != "ingest"):
        parser.error("--limit must be at least 1, and only works for ingest in dev")
    if args.env == "prd":
        check_prd_allowed()
    load_dotenv(ROOT / ".env")

    run = Run(args.name, args.env, args.full, args.limit)
    login = results.take_login()
    for step in steps:
        run_step(step, run, login)


if __name__ == "__main__":
    main()
