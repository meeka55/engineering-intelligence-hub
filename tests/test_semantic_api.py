from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.main import app
from app.retrieval.embeddings import DEFAULT_MODEL
from app.storage.sqlite import (
    get_chunk_embeddings,
    get_repository_chunks,
)

client = TestClient(app)


def configure_test_repository(tmp_path, monkeypatch):
    repository = tmp_path / "semantic-project"
    repository.mkdir()

    (repository / "auth.py").write_text(
        "def authenticate_user(token):\n"
        "    return validate_jwt(token)\n\n"
        "def generate_report():\n"
        "    return 'report'\n",
        encoding="utf-8",
    )

    database = tmp_path / "data" / "test.db"

    monkeypatch.setattr(get_settings(), "repository_root", tmp_path)
    monkeypatch.setattr(get_settings(), "database_path", database)

    response = client.post("/repositories/semantic-project/ingest")
    assert response.status_code == 200

    return database


def test_embedding_endpoint_indexes_repository(
    tmp_path,
    monkeypatch,
):
    database = configure_test_repository(tmp_path, monkeypatch)

    chunks = get_repository_chunks(database, "semantic-project")
    assert len(chunks) == 2

    def fake_embed_documents(texts, model_name):
        assert model_name == DEFAULT_MODEL
        return [
            [1.0, 0.0, 0.0] if "authenticate_user" in text
            else [0.0, 1.0, 0.0]
            for text in texts
        ]

    monkeypatch.setattr(
        "app.api.semantic.embed_documents",
        fake_embed_documents,
    )

    response = client.post("/repositories/semantic-project/embed")

    assert response.status_code == 200

    data = response.json()
    assert data["repository"] == "semantic-project"
    assert data["status"] == "indexed"
    assert data["model"] == DEFAULT_MODEL
    assert data["total_chunks"] == len(chunks)
    assert data["indexed_chunks"] == len(chunks)
    assert data["embedding_dimensions"] == 3

    stored = get_chunk_embeddings(
        database,
        "semantic-project",
        DEFAULT_MODEL,
    )
    assert len(stored) == len(chunks)


def test_semantic_search_endpoint_returns_ranked_results(
    tmp_path,
    monkeypatch,
):
    database = configure_test_repository(tmp_path, monkeypatch)

    chunks = get_repository_chunks(database, "semantic-project")

    from app.storage.sqlite import store_chunk_embeddings

    store_chunk_embeddings(
        database,
        "semantic-project",
        DEFAULT_MODEL,
        {
            chunks[0]["chunk_id"]: [1.0, 0.0, 0.0],
            chunks[1]["chunk_id"]: [0.0, 1.0, 0.0],
        },
    )

    monkeypatch.setattr(
        "app.api.semantic.embed_query",
        lambda query, model_name: [0.9, 0.1, 0.0],
    )

    response = client.get(
        "/repositories/semantic-project/semantic-search",
        params={"q": "user authentication"},
    )

    assert response.status_code == 200

    data = response.json()
    assert data["repository"] == "semantic-project"
    assert data["query"] == "user authentication"
    assert data["total_results"] == 2
    assert data["results"][0]["similarity"] > data["results"][1]["similarity"]
    assert data["results"][0]["content"]


def test_semantic_search_requires_embedding_index(
    tmp_path,
    monkeypatch,
):
    configure_test_repository(tmp_path, monkeypatch)

    monkeypatch.setattr(
        "app.api.semantic.embed_query",
        lambda query, model_name: [1.0, 0.0, 0.0],
    )

    response = client.get(
        "/repositories/semantic-project/semantic-search",
        params={"q": "authentication"},
    )

    assert response.status_code == 409


def test_embedding_endpoint_returns_404_for_unknown_repository(
    tmp_path,
    monkeypatch,
):
    monkeypatch.setattr(
        get_settings(),
        "database_path",
        tmp_path / "test.db",
    )

    response = client.post("/repositories/unknown-project/embed")

    assert response.status_code == 404


def test_semantic_search_returns_404_for_unknown_repository(
    tmp_path,
    monkeypatch,
):
    monkeypatch.setattr(
        get_settings(),
        "database_path",
        tmp_path / "test.db",
    )

    response = client.get(
        "/repositories/unknown-project/semantic-search",
        params={"q": "authentication"},
    )

    assert response.status_code == 404
