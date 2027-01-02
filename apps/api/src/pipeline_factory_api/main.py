"""The FastAPI app. `make app` runs it through local.py, and Vercel through vercel_app.py."""

from fastapi import APIRouter, FastAPI

from pipeline_factory_api.routes import metrics, pipelines

app = FastAPI(title="Pipeline Factory API")

api = APIRouter(prefix="/api")


@api.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


api.include_router(pipelines.router)
api.include_router(metrics.router)
app.include_router(api)
