import pytest

from app.evaluation.metrics import (
    mean_reciprocal_rank,
    precision_at_k,
    recall_at_k,
)


def test_precision_at_k():
    assert precision_at_k(
        ["a", "b", "c", "d"],
        {"a", "c"},
        4,
    ) == 0.5


def test_precision_at_k_uses_k_as_denominator():
    assert precision_at_k(["a"], {"a"}, 5) == 0.2


def test_precision_at_k_deduplicates_results():
    assert precision_at_k(
        ["a", "a", "b"],
        {"a", "b"},
        3,
    ) == pytest.approx(2 / 3)


def test_precision_at_k_returns_zero_for_empty_results():
    assert precision_at_k([], {"a"}, 5) == 0.0


def test_recall_at_k():
    assert recall_at_k(
        ["a", "b", "c"],
        {"a", "c", "d"},
        3,
    ) == pytest.approx(2 / 3)


def test_recall_at_k_returns_zero_for_no_relevant_documents():
    assert recall_at_k(["a", "b"], set(), 2) == 0.0


def test_recall_at_k_deduplicates_results():
    assert recall_at_k(
        ["a", "a", "b"],
        {"a", "b", "c"},
        3,
    ) == pytest.approx(2 / 3)


def test_mean_reciprocal_rank():
    assert mean_reciprocal_rank(
        ["a", "b", "c"],
        {"c"},
    ) == pytest.approx(1 / 3)


def test_mean_reciprocal_rank_uses_first_relevant_result():
    assert mean_reciprocal_rank(
        ["a", "b", "c"],
        {"b", "c"},
    ) == 0.5


def test_mean_reciprocal_rank_returns_zero_when_not_found():
    assert mean_reciprocal_rank(
        ["a", "b"],
        {"c"},
    ) == 0.0


def test_mean_reciprocal_rank_returns_zero_for_empty_relevant_set():
    assert mean_reciprocal_rank(["a", "b"], set()) == 0.0


@pytest.mark.parametrize("k", [0, -1, 1.5, True])
def test_precision_at_k_rejects_invalid_k(k):
    with pytest.raises(ValueError):
        precision_at_k(["a"], {"a"}, k)


@pytest.mark.parametrize("k", [0, -1, 1.5, True])
def test_recall_at_k_rejects_invalid_k(k):
    with pytest.raises(ValueError):
        recall_at_k(["a"], {"a"}, k)


from app.evaluation.benchmark import evaluate_retriever


def test_benchmark_calculates_query_and_aggregate_metrics():
    benchmark = [
        {
            "query": "JWT validation",
            "relevant_files": ["app/security.py"],
        },
        {
            "query": "Audit events",
            "relevant_files": ["app/audit.py"],
        },
    ]

    results = {
        "JWT validation": [
            {"path": "app/security.py"},
            {"path": "tests/test_security.py"},
        ],
        "Audit events": [
            {"path": "README.md"},
            {"path": "app/audit.py"},
        ],
    }

    report = evaluate_retriever(
        benchmark,
        lambda query, limit: results[query][:limit],
        k=2,
    )

    assert report["total_queries"] == 2
    assert report["k"] == 2
    assert report["metrics"]["precision_at_k"] == 0.5
    assert report["metrics"]["recall_at_k"] == 1.0
    assert report["metrics"]["mrr"] == 0.75
    assert len(report["query_results"]) == 2


def test_benchmark_deduplicates_retrieved_file_paths():
    benchmark = [
        {
            "query": "JWT validation",
            "relevant_files": ["app/security.py"],
        }
    ]

    results = [
        {"path": "app/security.py"},
        {"path": "app/security.py"},
        {"path": "tests/test_security.py"},
    ]

    report = evaluate_retriever(
        benchmark,
        lambda query, limit: results,
        k=2,
    )

    assert report["query_results"][0]["retrieved_files"] == [
        "app/security.py",
        "tests/test_security.py",
    ]
    assert report["metrics"]["precision_at_k"] == 0.5


def test_benchmark_handles_empty_retrieval_results():
    benchmark = [
        {
            "query": "Missing functionality",
            "relevant_files": ["app/missing.py"],
        }
    ]

    report = evaluate_retriever(
        benchmark,
        lambda query, limit: [],
        k=5,
    )

    assert report["metrics"]["precision_at_k"] == 0.0
    assert report["metrics"]["recall_at_k"] == 0.0
    assert report["metrics"]["mrr"] == 0.0


def test_benchmark_rejects_empty_benchmark():
    with pytest.raises(ValueError):
        evaluate_retriever([], lambda query, limit: [], k=5)


def test_benchmark_rejects_invalid_k():
    with pytest.raises(ValueError):
        evaluate_retriever(
            [{"query": "test", "relevant_files": ["app/test.py"]}],
            lambda query, limit: [],
            k=0,
        )


def test_benchmark_rejects_missing_query():
    with pytest.raises(ValueError):
        evaluate_retriever(
            [{"relevant_files": ["app/test.py"]}],
            lambda query, limit: [],
        )


def test_benchmark_rejects_missing_relevant_files():
    with pytest.raises(ValueError):
        evaluate_retriever(
            [{"query": "test", "relevant_files": []}],
            lambda query, limit: [],
        )


def test_benchmark_rejects_results_without_file_paths():
    with pytest.raises(ValueError):
        evaluate_retriever(
            [{"query": "test", "relevant_files": ["app/test.py"]}],
            lambda query, limit: [{"content": "missing path"}],
        )
