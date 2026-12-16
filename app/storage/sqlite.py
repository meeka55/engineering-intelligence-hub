import re
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from app.ingestion.service import RepositoryIngestionResult


SCHEMA = """
CREATE TABLE IF NOT EXISTS repositories (
    repository_name TEXT PRIMARY KEY,
    total_files INTEGER NOT NULL,
    total_chunks INTEGER NOT NULL,
    ingested_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS source_files (
    repository_name TEXT NOT NULL,
    path TEXT NOT NULL,
    extension TEXT NOT NULL,
    size_bytes INTEGER NOT NULL,
    line_count INTEGER NOT NULL,
    sha256 TEXT NOT NULL,
    PRIMARY KEY (repository_name, path),
    FOREIGN KEY (repository_name)
        REFERENCES repositories(repository_name)
        ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS chunks (
    repository_name TEXT NOT NULL,
    chunk_id TEXT NOT NULL,
    path TEXT NOT NULL,
    language TEXT NOT NULL,
    start_line INTEGER NOT NULL,
    end_line INTEGER NOT NULL,
    content TEXT NOT NULL,
    retrieval_text TEXT NOT NULL DEFAULT '',
    sha256 TEXT NOT NULL,
    symbol_name TEXT,
    symbol_type TEXT,
    PRIMARY KEY (repository_name, chunk_id),
    FOREIGN KEY (repository_name, path)
        REFERENCES source_files(repository_name, path)
        ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_chunks_repository
    ON chunks(repository_name);

CREATE INDEX IF NOT EXISTS idx_chunks_path
    ON chunks(repository_name, path);

CREATE INDEX IF NOT EXISTS idx_chunks_language
    ON chunks(repository_name, language);

CREATE INDEX IF NOT EXISTS idx_chunks_symbol
    ON chunks(repository_name, symbol_name);

CREATE TABLE IF NOT EXISTS chunk_embeddings (
    repository_name TEXT NOT NULL,
    chunk_id TEXT NOT NULL,
    model_name TEXT NOT NULL,
    dimensions INTEGER NOT NULL CHECK (dimensions > 0),
    embedding BLOB NOT NULL,
    indexed_at TEXT NOT NULL,
    PRIMARY KEY (repository_name, chunk_id, model_name),
    FOREIGN KEY (repository_name, chunk_id)
        REFERENCES chunks(repository_name, chunk_id)
        ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_chunk_embeddings_repository
    ON chunk_embeddings(repository_name, model_name);

CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(
    repository_name UNINDEXED,
    chunk_id UNINDEXED,
    path,
    symbol_name,
    content,
    retrieval_text,
    tokenize = 'unicode61'
);
"""


def get_connection(database_path: str | Path) -> sqlite3.Connection:
    """Create a SQLite connection with foreign-key enforcement."""

    path = Path(database_path).expanduser()
    path.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(path, timeout=30)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA busy_timeout = 30000")

    return connection


def _ensure_schema(connection: sqlite3.Connection) -> None:
    """Create or migrate the relational schema and contextual FTS index."""

    connection.executescript(SCHEMA)

    chunk_columns = {
        row["name"]
        for row in connection.execute("PRAGMA table_info(chunks)")
    }

    if "retrieval_text" not in chunk_columns:
        connection.execute(
            "ALTER TABLE chunks ADD COLUMN retrieval_text TEXT NOT NULL DEFAULT ''"
        )

    connection.execute(
        """
        UPDATE chunks
        SET retrieval_text = content
        WHERE retrieval_text = ''
        """
    )

    fts_columns = {
        row["name"]
        for row in connection.execute("PRAGMA table_info(chunks_fts)")
    }

    if "retrieval_text" not in fts_columns:
        connection.execute("DROP TABLE IF EXISTS chunks_fts")
        connection.execute(
            """
            CREATE VIRTUAL TABLE chunks_fts USING fts5(
                repository_name UNINDEXED,
                chunk_id UNINDEXED,
                path,
                symbol_name,
                content,
                retrieval_text,
                tokenize = 'unicode61'
            )
            """
        )
        connection.execute(
            """
            INSERT INTO chunks_fts (
                repository_name, chunk_id, path,
                symbol_name, content, retrieval_text
            )
            SELECT
                repository_name, chunk_id, path,
                COALESCE(symbol_name, ''), content, retrieval_text
            FROM chunks
            """
        )


def initialize_database(database_path: str | Path) -> None:
    """Create or migrate the relational schema and full-text search index."""

    with closing(get_connection(database_path)) as connection:
        connection.execute("PRAGMA journal_mode = WAL")
        _ensure_schema(connection)
        connection.commit()


def store_repository_ingestion(
    database_path: str | Path,
    result: RepositoryIngestionResult,
) -> dict:
    """Atomically replace the repository snapshot and its search index."""

    ingested_at = datetime.now(timezone.utc).isoformat()

    with closing(get_connection(database_path)) as connection:
        _ensure_schema(connection)
        connection.commit()

        try:
            connection.execute("BEGIN")

            connection.execute(
                """
                DELETE FROM chunks_fts
                WHERE repository_name = ?
                """,
                (result.repository_name,),
            )

            connection.execute(
                """
                DELETE FROM repositories
                WHERE repository_name = ?
                """,
                (result.repository_name,),
            )

            connection.execute(
                """
                INSERT INTO repositories (
                    repository_name,
                    total_files,
                    total_chunks,
                    ingested_at
                )
                VALUES (?, ?, ?, ?)
                """,
                (
                    result.repository_name,
                    result.total_files,
                    result.total_chunks,
                    ingested_at,
                ),
            )

            connection.executemany(
                """
                INSERT INTO source_files (
                    repository_name,
                    path,
                    extension,
                    size_bytes,
                    line_count,
                    sha256
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        result.repository_name,
                        item.path,
                        item.extension,
                        item.size_bytes,
                        item.line_count,
                        item.sha256,
                    )
                    for item in result.files
                ],
            )

            connection.executemany(
                """
                INSERT INTO chunks (
                    repository_name,
                    chunk_id,
                    path,
                    language,
                    start_line,
                    end_line,
                    content,
                    retrieval_text,
                    sha256,
                    symbol_name,
                    symbol_type
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        result.repository_name,
                        item.chunk_id,
                        item.path,
                        item.language,
                        item.start_line,
                        item.end_line,
                        item.content,
                        item.content + "\n\n" + getattr(result, "retrieval_context", {}).get(item.chunk_id, ""),
                        item.sha256,
                        item.symbol_name,
                        item.symbol_type,
                    )
                    for item in result.chunks
                ],
            )

            connection.executemany(
                """
                INSERT INTO chunks_fts (
                    repository_name,
                    chunk_id,
                    path,
                    symbol_name,
                    content,
                    retrieval_text
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        result.repository_name,
                        item.chunk_id,
                        item.path,
                        item.symbol_name or "",
                        item.content,
                        getattr(result, "retrieval_context", {}).get(item.chunk_id, ""),
                    )
                    for item in result.chunks
                ],
            )

            connection.commit()

        except Exception:
            connection.rollback()
            raise

    return {
        "repository_name": result.repository_name,
        "total_files": result.total_files,
        "total_chunks": result.total_chunks,
        "ingested_at": ingested_at,
    }


def store_chunk_embeddings(
    database_path: str | Path,
    repository_name: str,
    model_name: str,
    embeddings: dict[str, list[float]],
) -> dict:
    """Atomically replace a repository's embeddings for one model."""
    import numpy as np

    if not repository_name.strip() or not model_name.strip():
        raise ValueError("Repository name and model name must not be empty.")

    if not embeddings:
        raise ValueError("At least one chunk embedding is required.")

    indexed_at = datetime.now(timezone.utc).isoformat()
    prepared = []
    dimensions = None

    for chunk_id, vector in embeddings.items():
        if not chunk_id or not isinstance(vector, (list, tuple, np.ndarray)):
            raise ValueError("Each embedding must have a chunk ID and a vector.")

        values = np.asarray(vector, dtype=np.float32)

        if values.ndim != 1 or values.size == 0:
            raise ValueError("Embedding vectors must be non-empty one-dimensional arrays.")

        if not np.isfinite(values).all():
            raise ValueError("Embedding vectors must contain only finite values.")

        if dimensions is None:
            dimensions = int(values.size)
        elif values.size != dimensions:
            raise ValueError("All embedding vectors must have the same dimensions.")

        prepared.append((
            repository_name,
            chunk_id,
            model_name,
            int(values.size),
            values.tobytes(),
            indexed_at,
        ))

    with closing(get_connection(database_path)) as connection:
        try:
            connection.execute("BEGIN")
            connection.execute(
                "DELETE FROM chunk_embeddings WHERE repository_name = ? AND model_name = ?",
                (repository_name, model_name),
            )
            connection.executemany(
                """
                INSERT INTO chunk_embeddings (
                    repository_name, chunk_id, model_name,
                    dimensions, embedding, indexed_at
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                prepared,
            )
            connection.commit()
        except Exception:
            connection.rollback()
            raise

    return {
        "repository_name": repository_name,
        "model_name": model_name,
        "indexed_chunks": len(prepared),
        "dimensions": dimensions,
        "indexed_at": indexed_at,
    }


def get_chunk_embeddings(
    database_path: str | Path,
    repository_name: str,
    model_name: str,
) -> list[dict]:
    """Retrieve stored embeddings in deterministic chunk order."""
    with closing(get_connection(database_path)) as connection:
        rows = connection.execute(
            """
            SELECT chunk_id, dimensions, embedding, indexed_at
            FROM chunk_embeddings
            WHERE repository_name = ? AND model_name = ?
            ORDER BY chunk_id
            """,
            (repository_name, model_name),
        ).fetchall()

    return [
        {
            "chunk_id": row["chunk_id"],
            "dimensions": row["dimensions"],
            "embedding": row["embedding"],
            "indexed_at": row["indexed_at"],
        }
        for row in rows
    ]


def get_repository_summary(
    database_path: str | Path,
    repository_name: str,
) -> dict | None:
    """Return stored ingestion metadata for a repository."""

    with closing(get_connection(database_path)) as connection:
        row = connection.execute(
            """
            SELECT repository_name, total_files, total_chunks, ingested_at
            FROM repositories
            WHERE repository_name = ?
            """,
            (repository_name,),
        ).fetchone()

    return dict(row) if row else None


def get_repository_chunks(
    database_path: str | Path,
    repository_name: str,
) -> list[dict]:
    """Return stored chunks in deterministic source order."""

    with closing(get_connection(database_path)) as connection:
        rows = connection.execute(
            """
            SELECT
                chunk_id,
                path,
                language,
                start_line,
                end_line,
                content,
                retrieval_text,
                sha256,
                symbol_name,
                symbol_type
            FROM chunks
            WHERE repository_name = ?
            ORDER BY path, start_line, chunk_id
            """,
            (repository_name,),
        ).fetchall()

    return [dict(row) for row in rows]


def search_chunks(
    database_path: str | Path,
    repository_name: str,
    query: str,
    limit: int = 10,
) -> list[dict]:
    """Search repository chunks using FTS5 BM25 relevance ranking."""

    if not query or not query.strip():
        raise ValueError("Search query must not be empty.")

    if not 1 <= limit <= 100:
        raise ValueError("Search limit must be between 1 and 100.")

    terms = re.findall(r"[A-Za-z0-9_]+", query)

    if not terms:
        return []

    match_query = " OR ".join(
        f'"{term}"' for term in terms
    )

    with closing(get_connection(database_path)) as connection:
        rows = connection.execute(
            """
            SELECT
                chunks.chunk_id,
                chunks.path,
                chunks.language,
                chunks.start_line,
                chunks.end_line,
                chunks.content,
                chunks.sha256,
                chunks.symbol_name,
                chunks.symbol_type,
                bm25(chunks_fts, 0, 0, 2.0, 5.0, 1.0, 0.5) AS score
            FROM chunks_fts
            JOIN chunks
                ON chunks.repository_name = chunks_fts.repository_name
                AND chunks.chunk_id = chunks_fts.chunk_id
            WHERE chunks_fts MATCH ?
                AND chunks_fts.repository_name = ?
            ORDER BY score ASC, chunks.path, chunks.start_line
            LIMIT ?
            """,
            (
                match_query,
                repository_name,
                limit,
            ),
        ).fetchall()

    return [dict(row) for row in rows]


def semantic_search_chunks(
    database_path: str | Path,
    repository_name: str,
    query_embedding: list[float],
    model_name: str,
    limit: int = 10,
) -> list[dict]:
    """Rank repository chunks using cosine similarity."""

    import numpy as np

    if not 1 <= limit <= 100:
        raise ValueError("Search limit must be between 1 and 100.")

    if not model_name.strip():
        raise ValueError("Model name must not be empty.")

    query_vector = np.asarray(query_embedding, dtype=np.float32)

    if query_vector.ndim != 1 or query_vector.size == 0:
        raise ValueError("Query embedding must be a non-empty vector.")

    if not np.isfinite(query_vector).all():
        raise ValueError("Query embedding must contain only finite values.")

    query_norm = float(np.linalg.norm(query_vector))

    if query_norm == 0:
        raise ValueError("Query embedding must have a non-zero norm.")

    with closing(get_connection(database_path)) as connection:
        rows = connection.execute(
            """
            SELECT
                chunks.chunk_id,
                chunks.path,
                chunks.language,
                chunks.start_line,
                chunks.end_line,
                chunks.content,
                chunks.sha256,
                chunks.symbol_name,
                chunks.symbol_type,
                chunk_embeddings.dimensions,
                chunk_embeddings.embedding
            FROM chunk_embeddings
            JOIN chunks
                ON chunks.repository_name = chunk_embeddings.repository_name
                AND chunks.chunk_id = chunk_embeddings.chunk_id
            WHERE chunk_embeddings.repository_name = ?
                AND chunk_embeddings.model_name = ?
            """,
            (repository_name, model_name),
        ).fetchall()

    results = []

    for row in rows:
        if row["dimensions"] != query_vector.size:
            raise ValueError(
                "Query and stored embedding dimensions do not match."
            )

        stored_vector = np.frombuffer(
            row["embedding"],
            dtype=np.float32,
        )

        if stored_vector.size != query_vector.size:
            raise ValueError("Stored embedding data has invalid dimensions.")

        if not np.isfinite(stored_vector).all():
            raise ValueError("Stored embedding contains non-finite values.")

        stored_norm = float(np.linalg.norm(stored_vector))

        if stored_norm == 0:
            continue

        similarity = float(
            np.dot(query_vector, stored_vector)
            / (query_norm * stored_norm)
        )

        result = {
            key: row[key]
            for key in (
                "chunk_id",
                "path",
                "language",
                "start_line",
                "end_line",
                "content",
                "sha256",
                "symbol_name",
                "symbol_type",
            )
        }
        result["similarity"] = similarity
        results.append(result)

    results.sort(
        key=lambda item: (
            -item["similarity"],
            item["path"],
            item["start_line"],
        )
    )

    return results[:limit]


def search_chunks_by_match_query(
    database_path: str | Path,
    repository_name: str,
    match_query: str,
    limit: int = 10,
) -> list[dict]:
    """Search repository chunks using a pre-built FTS5 match expression."""

    if not match_query or not match_query.strip():
        raise ValueError("Search match query must not be empty.")

    if not 1 <= limit <= 100:
        raise ValueError("Search limit must be between 1 and 100.")

    with closing(get_connection(database_path)) as connection:
        rows = connection.execute(
            """
            SELECT
                chunks.chunk_id,
                chunks.path,
                chunks.language,
                chunks.start_line,
                chunks.end_line,
                chunks.content,
                chunks.sha256,
                chunks.symbol_name,
                chunks.symbol_type,
                bm25(chunks_fts, 0, 0, 2.0, 5.0, 1.0, 0.5) AS score
            FROM chunks_fts
            JOIN chunks
                ON chunks.repository_name = chunks_fts.repository_name
                AND chunks.chunk_id = chunks_fts.chunk_id
            WHERE chunks_fts MATCH ?
                AND chunks_fts.repository_name = ?
            ORDER BY score ASC, chunks.path, chunks.start_line
            LIMIT ?
            """,
            (
                match_query,
                repository_name,
                limit,
            ),
        ).fetchall()

    return [dict(row) for row in rows]
