"""A pipeline's saved results, and the runs that measure them again.

Runs only work with `make app`. See `check_may_run`.
"""

import asyncio
import threading
import time
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Request

from pipeline_factory_api import catalog, database, github, metrics
from pipeline_factory_api.contracts.metrics import (
    Check,
    Cost,
    Coverage,
    GitHubRun,
    Integration,
    Metrics,
)
from pipeline_factory_api.contracts.pipelines import PipelineDetail

router = APIRouter(prefix="/pipelines/{name}", tags=["metrics"])

READ_SECONDS = 10  # for all of it, because looking up the host has no limit of its own
KEEP_SECONDS = 60
KEEP_PROBLEM_SECONDS = 10

Results = tuple[Cost, Coverage, Integration]
# By pipeline: when to read again, and the results or why they can't be read. find_pipeline only
# lets through names that exist, so these can't grow past the number of pipelines.
kept: dict[str, tuple[float, Results | str]] = {}
locks: dict[str, threading.Lock] = {}


def find_pipeline(name: str) -> PipelineDetail:
    detail = catalog.get_pipeline(name)
    if detail is None:
        raise HTTPException(404, f"Unknown pipeline: {name}")
    return detail


def check_may_run(request: Request, sec_fetch_site: Annotated[str | None, Header()] = None) -> None:
    """Refuse runs on the hosted app, and from other websites open in the same browser."""
    if not runs_allowed(request):
        raise HTTPException(403, "Only an app started with `make app` can start runs.")
    # Browsers set this header themselves. The host is checked too, because a website can point its
    # own domain at this machine, and then counts as the same origin.
    local = request.url.hostname in ("localhost", "127.0.0.1")
    if sec_fetch_site != "same-origin" or not local:
        raise HTTPException(403, "Runs can only be started from the app's own page.")


def runs_allowed(request: Request) -> bool:
    return getattr(request.app.state, "runs_allowed", False)  # only local.py sets it


def checks_for(pipeline: PipelineDetail) -> list[Check]:
    """What can be measured. A whole run needs a transform, and coverage needs some code."""
    built = pipeline.steps_built
    checks: list[Check] = ["cost"] if metrics.has_whole_run(built) else []
    return [*checks, "coverage"] if built else checks


def read_results(pipeline: PipelineDetail) -> Results | str:
    """The results, or why they can't be read."""
    try:
        return metrics.read(pipeline.name, pipeline.steps_built)
    except database.Unavailable as error:
        return str(error)


def read_kept_results(pipeline: PipelineDetail) -> Results | str:
    """The same, but kept for a while, so that many visits don't open many database connections."""
    # Requests for the same pipeline wait here for the one that's reading, then use its answer.
    with locks.setdefault(pipeline.name, threading.Lock()):
        read_again_at, found = kept.get(pipeline.name, (0, ""))
        if time.time() >= read_again_at:
            found = read_results(pipeline)
            seconds = KEEP_PROBLEM_SECONDS if isinstance(found, str) else KEEP_SECONDS
            kept[pipeline.name] = (time.time() + seconds, found)
        return found


Pipeline = Annotated[PipelineDetail, Depends(find_pipeline)]


@router.get("/metrics")
async def get_metrics(request: Request, pipeline: Pipeline) -> Metrics:
    """The results, or why they can't be read. That isn't an error, so the page still works."""
    # Not kept in the local app, so that a new run shows up at once.
    read = read_results if runs_allowed(request) else read_kept_results
    try:
        found = await asyncio.wait_for(asyncio.to_thread(read, pipeline), READ_SECONDS)
    except TimeoutError:
        found = "The saved results took too long to load."
    problem = found if isinstance(found, str) else None
    cost, coverage, integration = (None, None, None) if isinstance(found, str) else found
    can_run = checks_for(pipeline) if runs_allowed(request) else []
    return Metrics(
        problem=problem, cost=cost, coverage=coverage, integration=integration, can_run=can_run
    )


@router.get("/runs/{check}", dependencies=[Depends(check_may_run)])
def get_latest_run(check: Check, pipeline: Pipeline) -> GitHubRun | None:
    """The last run that was started by hand."""
    try:
        return github.latest(check, pipeline.name)
    except github.GitHubError as error:
        raise HTTPException(502, str(error)) from None


@router.post("/runs/{check}", dependencies=[Depends(check_may_run)])
def start_run(check: Check, pipeline: Pipeline) -> GitHubRun:
    """Start a run from main. Nothing else in the request is read."""
    if check not in checks_for(pipeline):
        raise HTTPException(409, f"{pipeline.name} doesn't have the code for this yet.")
    try:
        return github.start(check, pipeline.name)
    except github.GitHubError as error:
        raise HTTPException(502, str(error)) from None
