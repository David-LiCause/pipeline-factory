"""The list of pipelines, and one pipeline."""

from fastapi import APIRouter, HTTPException

from pipeline_factory_api import catalog
from pipeline_factory_api.contracts.pipelines import PipelineDetail, PipelineSummary

router = APIRouter(prefix="/pipelines", tags=["pipelines"])


@router.get("")
def list_pipelines() -> list[PipelineSummary]:
    return catalog.list_pipelines()


@router.get("/{name}")
def get_pipeline(name: str) -> PipelineDetail:
    detail = catalog.get_pipeline(name)
    if detail is None:
        raise HTTPException(404, f"Unknown pipeline: {name}")
    return detail
