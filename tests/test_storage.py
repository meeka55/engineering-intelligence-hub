from dataclasses import replace
import sqlite3

import pytest

from app.ingestion.service import ingest_repository
from app.storage.sqlite import (
    get_repository_chunks,
    get_repository_summary,
    initialize_database,
    store_repository_ingestion,
)


def create_repository(tmp_path, name, filename="app.py", content=None):
    repository = tmp_path / name
    repository.mkdir()

    source = content or (
        "def authenticate():\n"
        "    return True\n"
    )

    (repository / filename).write_text(source, encoding="utf-8")
    return repository


def test_initializes_database(tmp_path):
    database = tmp_path / "storage" / "intelligence.db"

    initialize_database(database)

    assert database.exists()

    with sqlite3.connect(database) as connection:
        tables = {
            row[0]
            for row in connection.execute(
                """
                SELECT name FROM sqlite_master
                WHERE type = 'table'
                """
            )
        }

    assert {"repositories", "source_files", "chunks"} <= tables


def test_stores_repository_and_retrieves_chunks(tmp_path):
    repository = create_repository(tmp_path, "iam-project")
    database = tmp_path / "intelligence.db"

    result = ingest_repository(repository)
    stored = store_repository_ingestion(database, result)

    summary = get_repository_summary(database, "iam-project")
    chunks = get_repository_chunks(database, "iam-project")

    assert stored["repository_name"] == "iam-project"
    assert stored["total_files"] == result.total_files
    assert summary["total_chunks"] == result.total_chunks
    assert summary["ingested_at"]
    assert len(chunks) == result.total_chunks
    assert chunks[0]["content"] == result.chunks[0].content


def test_preserves_ast_symbol_metadata(tmp_path):
    repository = create_repository(
        tmp_path,
        "symbol-project",
        content=(
            "class AuthenticationService:\n"
            "    def authenticate(self):\n"
            "        return True\n"
        ),
    )
    database = tmp_path / "intelligence.db"

    result = ingest_repository(repository)
    store_repository_ingestion(database, result)

    chunks = get_repository_chunks(database, "symbol-project")
    class_chunk = next(
        chunk for chunk in chunks
        if chunk["symbol_name"] == "AuthenticationService"
    )

    assert class_chunk["symbol_type"] == "class"
    assert class_chunk["start_line"] == 1
    assert class_chunk["end_line"] == 3


def test_keeps_repositories_isolated(tmp_path):
    first = create_repository(tmp_path, "project-one")
    second = create_repository(
        tmp_path,
        "project-two",
        content="def authorize():\n    return False\n",
    )
    database = tmp_path / "intelligence.db"

    first_result = ingest_repository(first)
    second_result = ingest_repository(second)

    store_repository_ingestion(database, first_result)
    store_repository_ingestion(database, second_result)

    first_chunks = get_repository_chunks(database, "project-one")
    second_chunks = get_repository_chunks(database, "project-two")

    assert len(first_chunks) == 1
    assert len(second_chunks) == 1
    assert first_chunks[0]["content"] != second_chunks[0]["content"]


def test_reingestion_replaces_old_snapshot(tmp_path):
    repository = create_repository(tmp_path, "changing-project")
    database = tmp_path / "intelligence.db"

    first_result = ingest_repository(repository)
    store_repository_ingestion(database, first_result)

    (repository / "app.py").write_text(
        "def authorize():\n    return False\n",
        encoding="utf-8",
    )
    (repository / "README.md").write_text(
        "# Updated project\n",
        encoding="utf-8",
    )

    second_result = ingest_repository(repository)
    store_repository_ingestion(database, second_result)

    summary = get_repository_summary(database, "changing-project")
    chunks = get_repository_chunks(database, "changing-project")

    assert summary["total_files"] == 2
    assert summary["total_chunks"] == second_result.total_chunks
    assert len(chunks) == second_result.total_chunks
    assert all(
        "authenticate" not in chunk["content"]
        for chunk in chunks
    )


def test_failed_reingestion_preserves_previous_snapshot(tmp_path):
    repository = create_repository(tmp_path, "rollback-project")
    database = tmp_path / "intelligence.db"

    original_result = ingest_repository(repository)
    store_repository_ingestion(database, original_result)

    original_summary = get_repository_summary(
        database,
        "rollback-project",
    )
    original_chunks = get_repository_chunks(
        database,
        "rollback-project",
    )

    class InvalidResult:
        repository_name = "rollback-project"
        total_files = 1
        total_chunks = 1
        files = original_result.files
        chunks = []

    # A file/chunk foreign-key violation forces the transaction to fail.
    class InvalidChunk:
        chunk_id = "invalid"
        path = "missing.py"
        language = "python"
        start_line = 1
        end_line = 1
        content = "pass"
        sha256 = "invalid"
        symbol_name = None
        symbol_type = None

    InvalidResult.chunks = [InvalidChunk()]

    import pytest

    with pytest.raises(sqlite3.IntegrityError):
        store_repository_ingestion(database, InvalidResult())

    assert get_repository_summary(
        database,
        "rollback-project",
    ) == original_summary

    assert get_repository_chunks(
        database,
        "rollback-project",
    ) == original_chunks


def test_missing_repository_returns_empty_results(tmp_path):
    database = tmp_path / "intelligence.db"

    initialize_database(database)

    assert get_repository_summary(database, "unknown") is None
    assert get_repository_chunks(database, "unknown") == []


def test_bm25_search_returns_relevant_source_chunks(tmp_path):
    from app.storage.sqlite import search_chunks

    repository = create_repository(
        tmp_path,
        "search-project",
        content=(
            "def authenticate_user(token):\n"
            "    verified = validate_jwt(token)\n"
            "    return verified\n"
            "\n"
            "def calculate_total(items):\n"
            "    return sum(items)\n"
        ),
    )
    database = tmp_path / "intelligence.db"

    result = ingest_repository(repository)
    store_repository_ingestion(database, result)

    matches = search_chunks(
        database,
        "search-project",
        "authenticate JWT",
    )

    assert matches
    assert matches[0]["symbol_name"] == "authenticate_user"
    assert matches[0]["path"] == "app.py"
    assert matches[0]["start_line"] == 1
    assert "validate_jwt" in matches[0]["content"]


def test_bm25_search_isolated_by_repository(tmp_path):
    from app.storage.sqlite import search_chunks

    first = create_repository(
        tmp_path,
        "first-project",
        content="def authenticate_user():\n    return True\n",
    )
    second = create_repository(
        tmp_path,
        "second-project",
        content="def authenticate_user():\n    return False\n",
    )
    database = tmp_path / "intelligence.db"

    store_repository_ingestion(database, ingest_repository(first))
    store_repository_ingestion(database, ingest_repository(second))

    first_matches = search_chunks(
        database,
        "first-project",
        "authenticate",
    )
    second_matches = search_chunks(
        database,
        "second-project",
        "authenticate",
    )

    assert len(first_matches) == 1
    assert len(second_matches) == 1
    assert "True" in first_matches[0]["content"]
    assert "False" in second_matches[0]["content"]


def test_bm25_search_excludes_removed_chunks_after_reingestion(tmp_path):
    from app.storage.sqlite import search_chunks

    repository = create_repository(
        tmp_path,
        "updated-search-project",
        content="def authenticate_user():\n    return True\n",
    )
    database = tmp_path / "intelligence.db"

    store_repository_ingestion(database, ingest_repository(repository))

    (repository / "app.py").write_text(
        "def authorize_user():\n    return False\n",
        encoding="utf-8",
    )

    store_repository_ingestion(database, ingest_repository(repository))

    old_matches = search_chunks(
        database,
        "updated-search-project",
        "authenticate",
    )
    new_matches = search_chunks(
        database,
        "updated-search-project",
        "authorize",
    )

    assert old_matches == []
    assert len(new_matches) == 1
    assert new_matches[0]["symbol_name"] == "authorize_user"


def test_bm25_search_validates_query_and_limit(tmp_path):
    import pytest

    from app.storage.sqlite import search_chunks

    database = tmp_path / "intelligence.db"
    initialize_database(database)

    with pytest.raises(ValueError, match="must not be empty"):
        search_chunks(database, "sample-project", "   ")

    with pytest.raises(ValueError, match="between 1 and 100"):
        search_chunks(database, "sample-project", "JWT", limit=0)

    with pytest.raises(ValueError, match="between 1 and 100"):
        search_chunks(database, "sample-project", "JWT", limit=101)


def test_stores_and_retrieves_chunk_embeddings(tmp_path):
    import numpy as np

    from app.storage.sqlite import (
        get_chunk_embeddings,
        store_chunk_embeddings,
    )

    repository = create_repository(tmp_path, "embedding-project")
    database = tmp_path / "intelligence.db"

    result = ingest_repository(repository)
    store_repository_ingestion(database, result)

    chunk_id = result.chunks[0].chunk_id
    vector = [0.1, 0.2, 0.3, 0.4]

    stored = store_chunk_embeddings(
        database,
        "embedding-project",
        "test-model",
        {chunk_id: vector},
    )

    retrieved = get_chunk_embeddings(
        database,
        "embedding-project",
        "test-model",
    )

    assert stored["indexed_chunks"] == 1
    assert stored["dimensions"] == 4
    assert len(retrieved) == 1
    assert retrieved[0]["chunk_id"] == chunk_id

    restored = np.frombuffer(
        retrieved[0]["embedding"],
        dtype=np.float32,
    )

    assert restored.tolist() == pytest.approx(vector)


def test_embedding_indexes_are_isolated_by_model(tmp_path):
    from app.storage.sqlite import (
        get_chunk_embeddings,
        store_chunk_embeddings,
    )

    repository = create_repository(tmp_path, "model-project")
    database = tmp_path / "intelligence.db"

    result = ingest_repository(repository)
    store_repository_ingestion(database, result)
    chunk_id = result.chunks[0].chunk_id

    store_chunk_embeddings(
        database,
        "model-project",
        "model-one",
        {chunk_id: [0.1, 0.2]},
    )
    store_chunk_embeddings(
        database,
        "model-project",
        "model-two",
        {chunk_id: [0.3, 0.4]},
    )

    first = get_chunk_embeddings(database, "model-project", "model-one")
    second = get_chunk_embeddings(database, "model-project", "model-two")

    assert len(first) == 1
    assert len(second) == 1
    assert first[0]["embedding"] != second[0]["embedding"]


def test_reindexing_replaces_previous_model_embeddings(tmp_path):
    from app.storage.sqlite import (
        get_chunk_embeddings,
        store_chunk_embeddings,
    )

    repository = create_repository(tmp_path, "reindex-project")
    database = tmp_path / "intelligence.db"

    result = ingest_repository(repository)
    store_repository_ingestion(database, result)
    chunk_id = result.chunks[0].chunk_id

    store_chunk_embeddings(
        database,
        "reindex-project",
        "test-model",
        {chunk_id: [0.1, 0.2]},
    )
    store_chunk_embeddings(
        database,
        "reindex-project",
        "test-model",
        {chunk_id: [0.8, 0.9]},
    )

    retrieved = get_chunk_embeddings(
        database,
        "reindex-project",
        "test-model",
    )

    assert len(retrieved) == 1

    import numpy as np

    restored = np.frombuffer(
        retrieved[0]["embedding"],
        dtype=np.float32,
    )

    assert restored.tolist() == pytest.approx([0.8, 0.9])


def test_failed_embedding_replacement_preserves_previous_index(tmp_path):
    import pytest

    from app.storage.sqlite import (
        get_chunk_embeddings,
        store_chunk_embeddings,
    )

    repository = create_repository(tmp_path, "embedding-rollback")
    database = tmp_path / "intelligence.db"

    result = ingest_repository(repository)
    store_repository_ingestion(database, result)
    chunk_id = result.chunks[0].chunk_id

    store_chunk_embeddings(
        database,
        "embedding-rollback",
        "test-model",
        {chunk_id: [0.1, 0.2]},
    )

    with pytest.raises(sqlite3.IntegrityError):
        store_chunk_embeddings(
            database,
            "embedding-rollback",
            "test-model",
            {
                chunk_id: [0.8, 0.9],
                "missing-chunk": [0.3, 0.4],
            },
        )

    retrieved = get_chunk_embeddings(
        database,
        "embedding-rollback",
        "test-model",
    )

    import numpy as np

    restored = np.frombuffer(
        retrieved[0]["embedding"],
        dtype=np.float32,
    )

    assert restored.tolist() == pytest.approx([0.1, 0.2])


def test_embedding_storage_rejects_inconsistent_dimensions(tmp_path):
    import pytest

    from app.storage.sqlite import store_chunk_embeddings

    database = tmp_path / "intelligence.db"
    initialize_database(database)

    with pytest.raises(ValueError, match="same dimensions"):
        store_chunk_embeddings(
            database,
            "sample-project",
            "test-model",
            {
                "chunk-one": [0.1, 0.2],
                "chunk-two": [0.3, 0.4, 0.5],
            },
        )


def test_embedding_storage_rejects_non_finite_values(tmp_path):
    import math
    import pytest

    from app.storage.sqlite import store_chunk_embeddings

    database = tmp_path / "intelligence.db"
    initialize_database(database)

    with pytest.raises(ValueError, match="finite values"):
        store_chunk_embeddings(
            database,
            "sample-project",
            "test-model",
            {"chunk-one": [0.1, math.nan]},
        )


def test_reingestion_removes_old_chunk_embeddings(tmp_path):
    from app.storage.sqlite import (
        get_chunk_embeddings,
        store_chunk_embeddings,
    )

    repository = create_repository(tmp_path, "embedding-cleanup")
    database = tmp_path / "intelligence.db"

    first_result = ingest_repository(repository)
    store_repository_ingestion(database, first_result)

    chunk_id = first_result.chunks[0].chunk_id

    store_chunk_embeddings(
        database,
        "embedding-cleanup",
        "test-model",
        {chunk_id: [0.1, 0.2]},
    )

    (repository / "app.py").write_text(
        "def authorize():\n    return False\n",
        encoding="utf-8",
    )

    second_result = ingest_repository(repository)
    store_repository_ingestion(database, second_result)

    assert get_chunk_embeddings(
        database,
        "embedding-cleanup",
        "test-model",
    ) == []


def test_semantic_search_ranks_chunks_by_cosine_similarity(tmp_path):
    from app.storage.sqlite import (
        semantic_search_chunks,
        store_chunk_embeddings,
    )

    repository = create_repository(tmp_path, "semantic-project")
    database = tmp_path / "intelligence.db"

    (repository / "app.py").write_text(
        "def authenticate_user():\n    return True\n\n"
        "def generate_report():\n    return 'report'\n",
        encoding="utf-8",
    )

    result = ingest_repository(repository)
    store_repository_ingestion(database, result)

    auth_chunk = next(
        chunk for chunk in result.chunks
        if chunk.symbol_name == "authenticate_user"
    )
    report_chunk = next(
        chunk for chunk in result.chunks
        if chunk.symbol_name == "generate_report"
    )

    store_chunk_embeddings(
        database,
        "semantic-project",
        "test-model",
        {
            auth_chunk.chunk_id: [1.0, 0.0, 0.0],
            report_chunk.chunk_id: [0.0, 1.0, 0.0],
        },
    )

    results = semantic_search_chunks(
        database,
        "semantic-project",
        [0.9, 0.1, 0.0],
        "test-model",
        limit=2,
    )

    assert len(results) == 2
    assert results[0]["symbol_name"] == "authenticate_user"
    assert results[0]["similarity"] > results[1]["similarity"]
    assert results[0]["path"] == "app.py"
    assert results[0]["content"]
    assert results[0]["start_line"] > 0


def test_semantic_search_isolates_embedding_models(tmp_path):
    from app.storage.sqlite import (
        semantic_search_chunks,
        store_chunk_embeddings,
    )

    repository = create_repository(tmp_path, "semantic-models")
    database = tmp_path / "intelligence.db"

    result = ingest_repository(repository)
    store_repository_ingestion(database, result)
    chunk_id = result.chunks[0].chunk_id

    store_chunk_embeddings(
        database,
        "semantic-models",
        "model-one",
        {chunk_id: [1.0, 0.0]},
    )
    store_chunk_embeddings(
        database,
        "semantic-models",
        "model-two",
        {chunk_id: [0.0, 1.0]},
    )

    first = semantic_search_chunks(
        database, "semantic-models", [1.0, 0.0], "model-one"
    )
    second = semantic_search_chunks(
        database, "semantic-models", [1.0, 0.0], "model-two"
    )

    assert first[0]["similarity"] == pytest.approx(1.0)
    assert second[0]["similarity"] == pytest.approx(0.0)


def test_semantic_search_returns_empty_without_embeddings(tmp_path):
    from app.storage.sqlite import semantic_search_chunks

    database = tmp_path / "intelligence.db"
    initialize_database(database)

    results = semantic_search_chunks(
        database,
        "missing-project",
        [1.0, 0.0],
        "test-model",
    )

    assert results == []


def test_semantic_search_rejects_dimension_mismatch(tmp_path):
    import pytest

    from app.storage.sqlite import (
        semantic_search_chunks,
        store_chunk_embeddings,
    )

    repository = create_repository(tmp_path, "semantic-dimensions")
    database = tmp_path / "intelligence.db"

    result = ingest_repository(repository)
    store_repository_ingestion(database, result)

    store_chunk_embeddings(
        database,
        "semantic-dimensions",
        "test-model",
        {result.chunks[0].chunk_id: [1.0, 0.0]},
    )

    with pytest.raises(ValueError, match="dimensions"):
        semantic_search_chunks(
            database,
            "semantic-dimensions",
            [1.0, 0.0, 0.0],
            "test-model",
        )


def test_semantic_search_validates_query_embedding(tmp_path):
    import pytest

    from app.storage.sqlite import semantic_search_chunks

    database = tmp_path / "intelligence.db"
    initialize_database(database)

    with pytest.raises(ValueError, match="non-zero norm"):
        semantic_search_chunks(
            database, "sample-project", [0.0, 0.0], "test-model"
        )

    with pytest.raises(ValueError, match="finite values"):
        semantic_search_chunks(
            database, "sample-project", [1.0, float("nan")], "test-model"
        )

    with pytest.raises(ValueError, match="limit"):
        semantic_search_chunks(
            database, "sample-project", [1.0, 0.0], "test-model", limit=101
        )


def test_migrates_legacy_schema_and_preserves_existing_data(tmp_path):
    database = tmp_path / "legacy.db"

    with sqlite3.connect(database) as connection:
        connection.execute("PRAGMA foreign_keys = ON")

        connection.executescript(
            """
            CREATE TABLE repositories (
                repository_name TEXT PRIMARY KEY,
                total_files INTEGER NOT NULL,
                total_chunks INTEGER NOT NULL,
                ingested_at TEXT NOT NULL
            );

            CREATE TABLE source_files (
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

            CREATE TABLE chunks (
                repository_name TEXT NOT NULL,
                chunk_id TEXT NOT NULL,
                path TEXT NOT NULL,
                language TEXT NOT NULL,
                start_line INTEGER NOT NULL,
                end_line INTEGER NOT NULL,
                content TEXT NOT NULL,
                sha256 TEXT NOT NULL,
                symbol_name TEXT,
                symbol_type TEXT,
                PRIMARY KEY (repository_name, chunk_id),
                FOREIGN KEY (repository_name, path)
                    REFERENCES source_files(repository_name, path)
                    ON DELETE CASCADE
            );

            CREATE TABLE chunk_embeddings (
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

            CREATE VIRTUAL TABLE chunks_fts USING fts5(
                repository_name UNINDEXED,
                chunk_id UNINDEXED,
                path,
                symbol_name,
                content,
                tokenize = 'unicode61'
            );

            INSERT INTO repositories VALUES (
                'legacy-project', 1, 1, '2026-01-01T00:00:00+00:00'
            );

            INSERT INTO source_files VALUES (
                'legacy-project', 'app.py', '.py', 30, 2, 'file-hash'
            );

            INSERT INTO chunks VALUES (
                'legacy-project', 'legacy-chunk', 'app.py',
                'python', 1, 2,
                'def authenticate(): return True',
                'chunk-hash', 'authenticate', 'function'
            );

            INSERT INTO chunks_fts VALUES (
                'legacy-project', 'legacy-chunk', 'app.py',
                'authenticate', 'def authenticate(): return True'
            );

            INSERT INTO chunk_embeddings VALUES (
                'legacy-project', 'legacy-chunk', 'legacy-model',
                2, X'0000000000000000', '2026-01-01T00:00:00+00:00'
            );
            """
        )

    initialize_database(database)

    chunks = get_repository_chunks(database, "legacy-project")

    assert len(chunks) == 1
    assert chunks[0]["content"] == "def authenticate(): return True"
    assert chunks[0]["retrieval_text"] == chunks[0]["content"]

    with sqlite3.connect(database) as connection:
        fts_columns = {
            row[1]
            for row in connection.execute("PRAGMA table_info(chunks_fts)")
        }
        embedding_count = connection.execute(
            """
            SELECT COUNT(*) FROM chunk_embeddings
            WHERE repository_name = 'legacy-project'
            """
        ).fetchone()[0]
        fts_count = connection.execute(
            """
            SELECT COUNT(*) FROM chunks_fts
            WHERE chunks_fts MATCH 'authenticate'
            """
        ).fetchone()[0]

    assert "retrieval_text" in fts_columns
    assert embedding_count == 1
    assert fts_count == 1



def test_separates_semantic_text_from_keyword_context(tmp_path):
    repository = create_repository(
        tmp_path,
        "context-project",
        content="def authenticate():" + chr(10) + "    return True" + chr(10),
    )
    database = tmp_path / "intelligence.db"

    result = ingest_repository(repository)
    chunk = result.chunks[0]
    context = "caller invokes authentication through gatewaytoken"

    enriched_result = replace(
        result,
        retrieval_context={chunk.chunk_id: context},
    )

    store_repository_ingestion(database, enriched_result)

    chunks = get_repository_chunks(database, "context-project")

    assert len(chunks) == 1
    assert chunks[0]["content"] == chunk.content
    assert chunks[0]["retrieval_text"] == chunk.content + chr(10) * 2 + context

    with sqlite3.connect(database) as connection:
        fts_row = connection.execute(
            """
            SELECT content, retrieval_text
            FROM chunks_fts
            WHERE repository_name = ? AND chunk_id = ?
            """,
            ("context-project", chunk.chunk_id),
        ).fetchone()

    assert fts_row[0] == chunk.content
    assert fts_row[1] == context
