import logging
import re

from fastapi import APIRouter, HTTPException

from app.core.config import get_settings
from app.ingestion.service import ingest_repository
from app.storage.sqlite import (
    initialize_database,
    store_repository_ingestion,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/repositories", tags=["Repository Ingestion"])

REPOSITORY_NAME_PATTERN = re.compile(
    r"^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$"
)


@router.post("/{repository_name}/ingest")
def ingest_repository_endpoint(repository_name: str) -> dict:
    if not REPOSITORY_NAME_PATTERN.fullmatch(repository_name):
        raise HTTPException(
            status_code=400,
            detail="Invalid repository name.",
        )

    if repository_name in {".", ".."}:
        raise HTTPException(
            status_code=400,
            detail="Invalid repository name.",
        )

    settings = get_settings()
    repository_root = settings.repository_root.expanduser().resolve()
    repository_path = repository_root / repository_name

    if repository_path.is_symlink():
        raise HTTPException(
            status_code=400,
            detail="Symbolic link repositories are not supported.",
        )

    resolved_path = repository_path.resolve()

    if not resolved_path.is_relative_to(repository_root):
        raise HTTPException(
            status_code=400,
            detail="Repository path is outside the configured workspace.",
        )

    if not resolved_path.is_dir():
        raise HTTPException(
            status_code=404,
            detail="Repository not found in the configured workspace.",
        )

    try:
        result = ingest_repository(resolved_path)

    except (OSError, ValueError) as exc:
        logger.exception(
            "Repository ingestion failed for %s",
            repository_name,
        )
        raise HTTPException(
            status_code=400,
            detail="Repository ingestion failed.",
        ) from exc

    try:
        initialize_database(settings.database_path)

        storage_result = store_repository_ingestion(
            settings.database_path,
            result,
        )

    except Exception as exc:
        logger.exception(
            "Repository persistence failed for %s",
            repository_name,
        )
        raise HTTPException(
            status_code=500,
            detail="Repository ingestion completed but persistence failed.",
        ) from exc

    return {
        "repository": result.repository_name,
        "status": "completed",
        "total_files": result.total_files,
        "total_chunks": result.total_chunks,
        "language_counts": result.language_counts,
        "storage": {
            "status": "persisted",
            **storage_result,
        },
        "files": [
            {
                "path": item.path,
                "extension": item.extension,
                "size_bytes": item.size_bytes,
                "line_count": item.line_count,
                "sha256": item.sha256,
            }
            for item in result.files
        ],
        "chunks": [
            {
                "chunk_id": item.chunk_id,
                "path": item.path,
                "language": item.language,
                "start_line": item.start_line,
                "end_line": item.end_line,
                "content": item.content,
                "sha256": item.sha256,
                "symbol_name": item.symbol_name,
                "symbol_type": item.symbol_type,
            }
            for item in result.chunks
        ],
    }
