import pytest

from app.evaluation import service


def test_evaluation_service_compares_all_retrievers(monkeypatch, tmp_path):
    calls = {
        "keyword": 0,
        "embedding": 0,
        "semantic": 0,
    }

    def fake_keyword(database_path, repository_name, query, limit):
        calls["keyword"] += 1
        assert limit == 20
        return [{
            "path": "app/security.py",
            "chunk_id": "keyword-chunk-1",
            "start_line": 1,
        }]

    def fake_embed(query, model_name):
        calls["embedding"] += 1
        return [0.1, 0.2, 0.3]

    def fake_semantic(
        database_path,
        repository_name,
        query_vector,
        model_name,
        limit,
    ):
        calls["semantic"] += 1
        assert limit == 20
        return [{
            "path": "app/security.py",
            "chunk_id": "chunk-1",
            "start_line": 1,
        }]

    monkeypatch.setattr(service, "keyword_search_chunks", fake_keyword)
    monkeypatch.setattr(service, "embed_query", fake_embed)
    monkeypatch.setattr(service, "semantic_search_chunks", fake_semantic)

    benchmark = [
        {
            "query": "JWT validation",
            "relevant_files": ["app/security.py"],
        }
    ]

    report = service.evaluate_repository_retrieval(
        database_path=tmp_path / "test.db",
        repository_name="test-repository",
        benchmark=benchmark,
        k=2,
    )

    assert report["repository"] == "test-repository"
    assert report["evaluation_k"] == 2
    assert report["candidate_limit"] == 20
    assert set(report["retrievers"]) == {
        "keyword",
        "semantic",
        "hybrid",
    }

    for result in report["retrievers"].values():
        assert result["total_queries"] == 1
        assert result["metrics"]["precision_at_k"] == 0.5
        assert result["metrics"]["recall_at_k"] == 1.0
        assert result["metrics"]["mrr"] == 1.0

    assert calls["keyword"] == 2
    assert calls["embedding"] == 2
    assert calls["semantic"] == 2


@pytest.mark.parametrize("k", [0, -1, 101])
def test_evaluation_service_rejects_invalid_k(k, tmp_path):
    with pytest.raises(ValueError, match="k must be between"):
        service.evaluate_repository_retrieval(
            database_path=tmp_path / "test.db",
            repository_name="test-repository",
            benchmark=[],
            k=k,
        )


def test_hybrid_evaluation_requires_semantic_index(
    monkeypatch,
    tmp_path,
):
    monkeypatch.setattr(
        service,
        "keyword_search_chunks",
        lambda *args: [{"path": "app/security.py"}],
    )
    monkeypatch.setattr(
        service,
        "embed_query",
        lambda *args: [0.1, 0.2],
    )
    monkeypatch.setattr(
        service,
        "semantic_search_chunks",
        lambda *args: [],
    )

    benchmark = [
        {
            "query": "JWT validation",
            "relevant_files": ["app/security.py"],
        }
    ]

    with pytest.raises(
        ValueError,
        match="Semantic index is unavailable or empty",
    ):
        service.evaluate_repository_retrieval(
            database_path=tmp_path / "test.db",
            repository_name="test-repository",
            benchmark=benchmark,
            k=2,
        )
