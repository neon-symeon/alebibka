from fastapi import FastAPI

from .api import health

app = FastAPI(
    title="aleBibka",
    docs_url="/api/docs",
    redoc_url=None,
    openapi_url="/api/openapi.json",
)

app.include_router(health.router, prefix="/api")
