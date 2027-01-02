"""Turns a pipeline's saved results into what its Cost metrics and Test coverage tabs show."""

from typing import get_args

from pipeline_factory_api import database
from pipeline_factory_api.contracts.metrics import (
    Cost,
    CostRun,
    Coverage,
    CoverageRun,
    StepCost,
    TestsRun,
)
from pipeline_factory_api.contracts.pipelines import Step

QUERIES = {
    # Enough of the newest in dev and in prd to find the last complete run, however many there are.
    "steps": """
        select * from (
            select id, type, env, status, started_at, full_run, cost_usd, actions_url,
                row_number() over (partition by env order by started_at desc) as place
            from metrics.runs
            where pipeline = %(pipeline)s and type <> 'tests' and status <> 'running'
        ) as newest
        where place <= 300
        order by started_at desc
    """,
    "last_tests": """
        select id, started_at, actions_url from metrics.runs
        where pipeline = %(pipeline)s and type = 'tests' and status <> 'running'
        order by started_at desc limit 1
    """,
    "last_coverage": """
        select r.id, r.started_at, r.actions_url, c.* from metrics.runs r
        join metrics.coverage c on c.run_id = r.id
        where r.pipeline = %(pipeline)s and r.type = 'tests' and r.status <> 'running'
        order by r.started_at desc limit 1
    """,
}


def read(pipeline: str, built: list[Step]) -> tuple[Cost, Coverage]:
    found = database.read(QUERIES, {"pipeline": pipeline})
    return cost(found["steps"], built), coverage(found["last_tests"], found["last_coverage"])


def cost(rows: list[dict], built: list[Step]) -> Cost:
    """The last complete run, from prd if it has any results. `rows` has the newest first."""
    env = "prd" if any(row["env"] == "prd" for row in rows) else "dev"
    groups: dict[str, list[dict]] = {}
    for row in rows:
        if row["env"] == env:
            # Each step is its own job, and the link to the GitHub run ties them together.
            groups.setdefault(row["actions_url"] or row["id"], []).append(row)
    runs = sorted(
        (cost_run(group, built) for group in groups.values()),
        key=lambda run: run.started_at,
        reverse=True,
    )
    last = runs[0] if runs else None
    shown = next((run for run in runs if run.total_usd is not None), last)
    return Cost(
        run=shown,
        newer=None if shown is last else last,
        last_saved_at=rows[0]["started_at"] if rows else None,
    )


def cost_run(rows: list[dict], built: list[Step]) -> CostRun:
    """One GitHub run. "Re-run failed jobs" adds another row for a step, so the newest counts."""
    last: dict[str, dict] = {}
    for row in rows:
        last.setdefault(row["type"], row)
    steps = [
        StepCost(step=step, status=last[step]["status"], cost_usd=last[step]["cost_usd"])
        for step in get_args(Step)
        if step in last
    ]
    missing = [step for step in built if step not in last]
    complete = not missing and all(s.status == "passed" and s.cost_usd is not None for s in steps)
    return CostRun(
        env=rows[0]["env"],
        started_at=min(row["started_at"] for row in last.values()),
        full_run=any(row["full_run"] for row in last.values()),
        actions_url=rows[0]["actions_url"],
        steps=steps,
        missing=missing,
        total_usd=sum(s.cost_usd for s in steps) if complete else None,
    )


def coverage(last_tests: list[dict], last_coverage: list[dict]) -> Coverage:
    """A run that failed early has no coverage, so the last one that has some is shown."""
    run = CoverageRun(**last_coverage[0]) if last_coverage else None
    unmeasured = last_tests and (not run or last_tests[0]["id"] != last_coverage[0]["id"])
    return Coverage(run=run, newer=TestsRun(**last_tests[0]) if unmeasured else None)
