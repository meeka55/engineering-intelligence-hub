from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.main import app
from app.retrieval.embeddings import DEFAULT_MODEL
from app.storage.sqlite import (
    get_repository_chunks,
    store_chunk_embeddings,
)

client = TestClient(app)


def configure_test_repository(tmp_path, monkeypatch, index=True):
    repository = tmp_path / "hybrid-project"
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

    response = client.post("/repositories/hybrid-project/ingest")
    assert response.status_code == 200

    chunks = get_repository_chunks(database, "hybrid-project")

    if index:
        store_chunk_embeddings(
            database,
            "hybrid-project",
            DEFAULT_MODEL,
            {
                chunks[0]["chunk_id"]: [1.0, 0.0, 0.0],
                chunks[1]["chunk_id"]: [0.0, 1.0, 0.0],
            },
        )

    monkeypatch.setattr(
        "app.api.hybrid.embed_query",
        lambda query, model_name: [0.9, 0.1, 0.0],
    )

    return database, chunks


def test_hybrid_search_combines_keyword_and_semantic_results(
    tmp_path,
    monkeypatch,
):
    configure_test_repository(tmp_path, monkeypatch)

    response = client.get(
        "/repositories/hybrid-project/hybrid-search",
        params={"q": "authenticate user"},
    )

    assert response.status_code == 200

    data = response.json()
    assert data["repository"] == "hybrid-project"
    assert data["fusion_method"] == "reciprocal_rank_fusion"
    assert data["rrf_constant"] == 60
    assert data["retrieval_sources"]["keyword_results"] >= 1
    assert data["retrieval_sources"]["semantic_results"] == 2
    assert data["total_results"] >= 1


def test_hybrid_search_returns_rrf_scores_and_source_ranks(
    tmp_path,
    monkeypatch,
):
    configure_test_repository(tmp_path, monkeypatch)

    response = client.get(
        "/repositories/hybrid-project/hybrid-search",
        params={"q": "authenticate user"},
    )

    assert response.status_code == 200

    results = response.json()["results"]

    assert all(item["rrf_score"] > 0 for item in results)
    assert all(item["retrieval_ranks"] for item in results)


def test_hybrid_search_returns_404_for_unknown_repository(
    tmp_path,
    monkeypatch,
):
    monkeypatch.setattr(
        get_settings(),
        "database_path",
        tmp_path / "test.db",
    )

    response = client.get(
        "/repositories/unknown-project/hybrid-search",
        params={"q": "authentication"},
    )

    assert response.status_code == 404


def test_hybrid_search_requires_semantic_index(
    tmp_path,
    monkeypatch,
):
    configure_test_repository(tmp_path, monkeypatch, index=False)

    response = client.get(
        "/repositories/hybrid-project/hybrid-search",
        params={"q": "authenticate user"},
    )

    assert response.status_code == 409


def test_hybrid_search_rejects_missing_query():
    response = client.get(
        "/repositories/hybrid-project/hybrid-search",
    )

    assert response.status_code == 422


def test_hybrid_search_rejects_empty_query():
    response = client.get(
        "/repositories/hybrid-project/hybrid-search",
        params={"q": ""},
    )

    assert response.status_code == 422


def test_hybrid_search_rejects_query_over_500_characters():
    response = client.get(
        "/repositories/hybrid-project/hybrid-search",
        params={"q": "a" * 501},
    )

    assert response.status_code == 422


def test_hybrid_search_rejects_invalid_limit():
    response = client.get(
        "/repositories/hybrid-project/hybrid-search",
        params={"q": "authentication", "limit": 101},
    )

    assert response.status_code == 422
