from fastapi import APIRouter, HTTPException, Query

from app.core.config import get_settings
from app.storage.sqlite import (
    get_repository_summary,
    initialize_database,
    search_chunks,
)

router = APIRouter(prefix="/repositories", tags=["Repository Search"])


@router.get("/{repository_name}/search")
def search_repository(
    repository_name: str,
    q: str = Query(min_length=1, max_length=500),
    limit: int = Query(default=10, ge=1, le=100),
) -> dict:
    settings = get_settings()

    initialize_database(settings.database_path)

    summary = get_repository_summary(
        settings.database_path,
        repository_name,
    )

    if summary is None:
        raise HTTPException(
            status_code=404,
            detail="Repository has not been ingested.",
        )

    try:
        results = search_chunks(
            settings.database_path,
            repository_name,
            q,
            limit,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

    return {
        "repository": repository_name,
        "query": q,
        "total_results": len(results),
        "results": results,
    }
