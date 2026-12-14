from fastapi import FastAPI

from app.api.health import router as health_router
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


@app.get("/", tags=["General"])
def root() -> dict[str, str]:
    return {
        "application": settings.app_name,
        "status": "running",
        "version": "0.1.0",
    }
