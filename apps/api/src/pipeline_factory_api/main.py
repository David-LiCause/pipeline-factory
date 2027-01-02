"""The FastAPI app. `make app` runs it."""

from fastapi import APIRouter, FastAPI

from pipeline_factory_api.routes import pipelines

app = FastAPI(title="Pipeline Factory API")

api = APIRouter(prefix="/api")


@api.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


api.include_router(pipelines.router)
app.include_router(api)
