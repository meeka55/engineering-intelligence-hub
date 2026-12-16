from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from app.ingestion.chunking import SourceChunk, chunk_source_file
from app.ingestion.repository import SourceFile, scan_repository
from app.retrieval.context import (
    build_chunk_context,
    build_repository_context,
)


@dataclass(frozen=True)
class RepositoryIngestionResult:
    repository_name: str
    files: list[SourceFile]
    chunks: list[SourceChunk]
    language_counts: dict[str, int]
    retrieval_context: dict[str, str] = field(default_factory=dict)

    @property
    def total_files(self) -> int:
        return len(self.files)

    @property
    def total_chunks(self) -> int:
        return len(self.chunks)


def ingest_repository(
    repository_path: str | Path,
    chunk_size_lines: int = 80,
    overlap_lines: int = 10,
    chunking_strategy: str = "ast",
) -> RepositoryIngestionResult:
    """Scan a repository and generate source chunks and retrieval context."""

    if chunking_strategy not in {"line", "ast"}:
        raise ValueError(
            "Chunking strategy must be 'line' or 'ast'."
        )

    root = Path(repository_path).expanduser().resolve()
    files = scan_repository(root)

    chunks: list[SourceChunk] = []
    python_sources: dict[str, str] = {}

    for source_file in files:
        source_path = root / source_file.path

        if source_path.suffix.lower() == ".py":
            python_sources[source_file.path] = source_path.read_text(
                encoding="utf-8",
                errors="replace",
            )

        file_chunks = chunk_source_file(
            repository_path=root,
            relative_path=source_file.path,
            chunk_size_lines=chunk_size_lines,
            overlap_lines=overlap_lines,
            strategy=chunking_strategy,
        )
        chunks.extend(file_chunks)

    repository_context = build_repository_context(python_sources)

    retrieval_context = {}

    for chunk in chunks:
        source_context = repository_context.get(chunk.path)

        retrieval_context[chunk.chunk_id] = build_chunk_context(
            {
                "path": chunk.path,
                "language": chunk.language,
                "symbol_name": chunk.symbol_name,
                "symbol_type": chunk.symbol_type,
            },
            source_context,
        )

    language_counts = Counter(
        chunk.language for chunk in chunks
    )

    return RepositoryIngestionResult(
        repository_name=root.name,
        files=files,
        chunks=chunks,
        language_counts=dict(sorted(language_counts.items())),
        retrieval_context=retrieval_context,
    )
