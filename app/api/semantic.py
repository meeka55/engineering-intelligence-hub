import logging

from fastapi import APIRouter, HTTPException, Query

from app.core.config import get_settings
from app.retrieval.embeddings import (
    DEFAULT_MODEL,
    embed_documents,
    embed_query,
)
from app.storage.sqlite import (
    get_repository_chunks,
    get_repository_summary,
    initialize_database,
    semantic_search_chunks,
    store_chunk_embeddings,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/repositories", tags=["Semantic Search"])


@router.post("/{repository_name}/embed")
def embed_repository(
    repository_name: str,
    model_name: str = Query(default=DEFAULT_MODEL, min_length=1, max_length=200),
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

    chunks = get_repository_chunks(
        settings.database_path,
        repository_name,
    )

    if not chunks:
        raise HTTPException(
            status_code=400,
            detail="Repository contains no chunks to embed.",
        )

    try:
        vectors = embed_documents(
            [
                chunk.get("retrieval_text") or chunk["content"]
                for chunk in chunks
            ],
            model_name,
        )

        if len(vectors) != len(chunks):
            raise ValueError("Embedding count does not match chunk count.")

        embeddings = {
            chunk["chunk_id"]: vector
            for chunk, vector in zip(chunks, vectors)
        }

        storage_result = store_chunk_embeddings(
            settings.database_path,
            repository_name,
            model_name,
            embeddings,
        )

    except Exception as exc:
        logger.exception(
            "Repository embedding failed for %s",
            repository_name,
        )
        raise HTTPException(
            status_code=500,
            detail="Repository embedding failed.",
        ) from exc

    return {
        "repository": repository_name,
        "status": "indexed",
        "model": model_name,
        "total_chunks": len(chunks),
        "embedding_dimensions": storage_result["dimensions"],
        "indexed_chunks": storage_result["indexed_chunks"],
    }


@router.get("/{repository_name}/semantic-search")
def semantic_search_repository(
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
        query_vector = embed_query(q, model_name)

        results = semantic_search_chunks(
            settings.database_path,
            repository_name,
            query_vector,
            model_name,
            limit,
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

    except Exception as exc:
        logger.exception(
            "Semantic search failed for %s",
            repository_name,
        )
        raise HTTPException(
            status_code=500,
            detail="Semantic search failed.",
        ) from exc

    if not results:
        raise HTTPException(
            status_code=409,
            detail=(
                "Semantic index is unavailable or empty. "
                "Run the repository embedding endpoint first."
            ),
        )

    return {
        "repository": repository_name,
        "query": q,
        "model": model_name,
        "total_results": len(results),
        "results": results,
    }
