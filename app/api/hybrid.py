import logging

from fastapi import APIRouter, HTTPException, Query

from app.core.config import get_settings
from app.retrieval.embeddings import DEFAULT_MODEL, embed_query
from app.retrieval.hybrid import reciprocal_rank_fusion
from app.storage.sqlite import (
    get_repository_summary,
    initialize_database,
    search_chunks,
    semantic_search_chunks,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/repositories", tags=["Hybrid Search"])


@router.get("/{repository_name}/hybrid-search")
def hybrid_search_repository(
    repository_name: str,
    q: str = Query(min_length=1, max_length=500),
    limit: int = Query(default=10, ge=1, le=100),
    model_name: str = Query(
        default=DEFAULT_MODEL,
        min_length=1,
        max_length=200,
    ),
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
        keyword_results = search_chunks(
            settings.database_path,
            repository_name,
            q,
            limit,
        )

        query_vector = embed_query(q, model_name)

        semantic_results = semantic_search_chunks(
            settings.database_path,
            repository_name,
            query_vector,
            model_name,
            limit,
        )

        if not semantic_results:
            raise HTTPException(
                status_code=409,
                detail=(
                    "Semantic index is unavailable or empty. "
                    "Run the repository embedding endpoint first."
                ),
            )

        results = reciprocal_rank_fusion(
            [keyword_results, semantic_results],
            limit=limit,
        )

    except HTTPException:
        raise

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

    except Exception as exc:
        logger.exception(
            "Hybrid search failed for %s",
            repository_name,
        )
        raise HTTPException(
            status_code=500,
            detail="Hybrid search failed.",
        ) from exc

    return {
        "repository": repository_name,
        "query": q,
        "model": model_name,
        "fusion_method": "reciprocal_rank_fusion",
        "rrf_constant": 60,
        "retrieval_sources": {
            "keyword_results": len(keyword_results),
            "semantic_results": len(semantic_results),
        },
        "total_results": len(results),
        "results": results,
    }
