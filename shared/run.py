"""The one command line: runs a step of a pipeline, or all of them in order.

uv run python -m shared.run <ingest|transform|export|pipeline> <name> [--env dev|prd] [--full]
"""

from __future__ import annotations

import argparse
import importlib
import time

from dotenv import load_dotenv

from shared import dbt
from shared.settings import ROOT, Run, check_prd_allowed

STEPS = ["ingest", "transform", "export"]
PIPELINES = ROOT / "pipelines"


def has_step(name: str, step: str) -> bool:
    # Look for the file, because git can leave an empty-looking folder behind.
    file = "dbt_project.yml" if step == "transform" else "__init__.py"
    return (PIPELINES / name / step / file).exists()


def run_step(step: str, run: Run) -> None:
    """Errors propagate, so a failure exits non-zero and later steps don't run."""
    target = "a local DuckDB file" if run.limit else run.env
    print(f"{run.name}: {step} in {target}", flush=True)
    started = time.monotonic()
    if step == "transform":
        dbt.run(run)
    else:
        importlib.import_module(f"pipelines.{run.name}.{step}").run(run)
    print(f"{run.name}: {step} finished in {time.monotonic() - started:.0f}s", flush=True)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m shared.run")
    parser.add_argument("step", choices=[*STEPS, "pipeline"], help="pipeline runs them all")
    parser.add_argument("name", help="a folder in pipelines/")
    parser.add_argument("--env", choices=["dev", "prd"], default="dev")
    parser.add_argument("--full", action="store_true", help="drop saved state and redo it all")
    parser.add_argument("--limit", type=int, help="ingest N pages into a local DuckDB file")
    args = parser.parse_args(argv)

    # Checked before the name is used to import anything.
    names = sorted(path.name for path in PIPELINES.iterdir() if (path / "__init__.py").exists())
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
    for step in steps:
        run_step(step, run)


if __name__ == "__main__":
    main()
