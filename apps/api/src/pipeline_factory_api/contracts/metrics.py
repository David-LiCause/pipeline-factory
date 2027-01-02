"""What the metrics and run routes return. Mirrored in `apps/web/src/api/metrics.ts`."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel

from pipeline_factory_api.contracts.pipelines import Step

Check = Literal["cost", "coverage"]  # what a run button measures


class StepCost(BaseModel):
    step: Step
    status: Literal["passed", "failed"]
    cost_usd: float | None  # 0 if BigQuery billed nothing, None if it couldn't be looked up


class CostRun(BaseModel):
    """One run on GitHub Actions, with the last result of each step."""

    env: Literal["dev", "prd"]
    started_at: datetime
    full_run: bool  # dropped its saved state and redid everything
    actions_url: str | None
    steps: list[StepCost]  # in order
    missing: list[Step]  # built, but with no result in this run
    total_usd: float | None  # None unless every step passed and has a cost


class Cost(BaseModel):
    run: CostRun | None  # the last complete run or, if there's none, the last run
    newer: CostRun | None  # the last run, if it isn't the one above
    last_saved_at: datetime | None  # when the newest result started, in dev or prd


class IntegrationRun(BaseModel):
    """One run of the whole pipeline in dev."""

    status: Literal["passed", "failed", "incomplete"]  # incomplete: a step has no saved result
    started_at: datetime
    actions_url: str | None
    failed: list[Step]
    missing: list[Step]  # built, but with no result in this run


class Integration(BaseModel):
    run: IntegrationRun | None  # the last that passed or failed or, if there's none, the last run
    newer: IntegrationRun | None  # the last run, if it isn't the one above


class TestsRun(BaseModel):
    started_at: datetime
    actions_url: str | None


class CoverageRun(TestsRun):
    lines_covered: int
    lines_total: int
    tests_passed: int
    tests_failed: int
    models_total: int | None  # these three are None without a transform
    models_tested: int | None
    keys_tested: int | None


class Coverage(BaseModel):
    run: CoverageRun | None  # the last run that measured anything
    newer: TestsRun | None  # the last run, if it failed before it measured anything


class Metrics(BaseModel):
    problem: str | None  # why the results can't be read. Then the next three are None
    cost: Cost | None
    coverage: Coverage | None
    integration: Integration | None
    can_run: list[Check]  # which run buttons to show. Always empty on the hosted app


class GitHubRun(BaseModel):
    id: int
    status: Literal["running", "completed"]  # "running" includes waiting to start
    url: str
    started_at: datetime
