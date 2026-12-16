from fastapi import FastAPI

from app.api.evaluation import router as evaluation_router
from app.api.health import router as health_router
from app.api.hybrid import router as hybrid_router
from app.api.ingestion import router as ingestion_router
from app.api.search import router as search_router
from app.api.semantic import router as semantic_router
from app.core.config import get_settings
from app.core.logging import configure_logging

configure_logging()
settings = get_settings()

app = FastAPI(
    title=settings.app_name,
    description=(
        "An AI-powered platform for engineering knowledge "
        "and security intelligence."
    ),
    version="0.1.0",
)

app.include_router(health_router)
app.include_router(hybrid_router)
app.include_router(ingestion_router)
app.include_router(search_router)
app.include_router(semantic_router)
app.include_router(evaluation_router)


@app.get("/", tags=["General"])
def root() -> dict[str, str]:
    return {
        "application": settings.app_name,
        "status": "running",
        "version": "0.1.0",
    }
