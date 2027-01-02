"""Finds the pipelines, and reads what the app shows from their folders.

Everything is read again for each request, so a README that changes shows up at once.
"""

from pathlib import Path
from typing import get_args

from pipeline_factory_api import graph
from pipeline_factory_api.contracts.pipelines import PipelineDetail, PipelineSummary, Step
from pipeline_factory_api.models import read_models
from shared.readme import HEADER, Readme, parse_readme
from shared.settings import ROOT

PIPELINES = ROOT / "pipelines"


def pipeline_names() -> list[str]:
    """Every folder with a README, including pipelines that have no code yet."""
    return sorted(file.parent.name for file in PIPELINES.glob("*/README.md"))


def list_pipelines() -> list[PipelineSummary]:
    return [summary(name, parse_readme(read(name), name)) for name in pipeline_names()]


def get_pipeline(name: str) -> PipelineDetail | None:
    """One pipeline, or None if there's none with that name."""
    # The name comes from a URL, so only use it in a path once it's known to be a pipeline.
    if name not in pipeline_names():
        return None
    text = read(name)
    readme = parse_readme(text, name)
    return PipelineDetail(
        **summary(name, readme).model_dump(),
        readme=HEADER.sub("", text).strip(),
        graph=graph.build(readme, read_models(PIPELINES / name / "transform")),
    )


def read(name: str) -> str:
    return (PIPELINES / name / "README.md").read_text()


def summary(name: str, readme: Readme) -> PipelineSummary:
    built = [step for step in get_args(Step) if has_step(PIPELINES / name, step)]
    return PipelineSummary(
        name=name,
        purpose=one_line(readme.intent("Purpose")),
        in_progress=in_progress(readme, built),
        approved=readme.approved,
        steps_built=built,
    )


def in_progress(readme: Readme, built: list[Step]) -> bool:
    """Whether a step is still to be planned or built. Only an export can be planned as "None."

    This is about the code. Whether the owner has approved the README is `approved`.
    """
    if "Data export" not in readme.entries:
        return True
    planned = {"ingest", "transform"} | ({"export"} if readme.tables("Data export") else set())
    return not planned <= set(built)


def has_step(folder: Path, step: str) -> bool:
    """Whether a step has code. The same rule as shared/run.py, which needs packages this can't."""
    file = "dbt_project.yml" if step == "transform" else "__init__.py"
    return (folder / step / file).exists()


def one_line(text: str) -> str:
    return " ".join(text.split())
