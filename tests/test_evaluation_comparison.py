import pytest

from app.evaluation.comparison import compare_evaluations


def make_evaluation(precision, recall, mrr, model="model-a"):
    return {
        "repository": "repo-a",
        "model": model,
        "evaluation_k": 5,
        "benchmark": [{"query": "JWT validation", "relevant_files": ["app/auth.py"]}],
        "retrievers": {
            "keyword": {
                "metrics": {
                    "precision_at_k": precision,
                    "recall_at_k": recall,
                    "mrr": mrr,
                }
            }
        },
    }


def test_detects_improvements():
    baseline = make_evaluation(0.4, 0.6, 0.5)
    current = make_evaluation(0.5, 0.8, 0.75)

    result = compare_evaluations(baseline, current)
    metrics = result["comparisons"]["keyword"]

    assert metrics["precision_at_k"]["status"] == "improved"
    assert metrics["recall_at_k"]["absolute_change"] == pytest.approx(0.2)
    assert metrics["mrr"]["percentage_change"] == pytest.approx(50.0)


def test_detects_regressions():
    baseline = make_evaluation(0.8, 0.9, 1.0)
    current = make_evaluation(0.6, 0.7, 0.5)

    result = compare_evaluations(baseline, current)

    assert result["comparisons"]["keyword"]["mrr"]["status"] == "regressed"


def test_detects_unchanged_metrics():
    evaluation = make_evaluation(0.5, 0.7, 0.8)

    result = compare_evaluations(evaluation, evaluation)

    assert result["comparisons"]["keyword"]["mrr"]["status"] == "unchanged"


def test_handles_zero_baseline_percentage():
    baseline = make_evaluation(0.0, 0.0, 0.0)
    current = make_evaluation(0.2, 0.3, 0.5)

    result = compare_evaluations(baseline, current)

    metric = result["comparisons"]["keyword"]["mrr"]

    assert metric["absolute_change"] == pytest.approx(0.5)
    assert metric["percentage_change"] is None
    assert metric["status"] == "improved"


def test_rejects_different_repositories():
    baseline = make_evaluation(0.4, 0.6, 0.5)
    current = make_evaluation(0.5, 0.8, 0.75)
    current["repository"] = "repo-b"

    with pytest.raises(ValueError, match="repository"):
        compare_evaluations(baseline, current)


def test_rejects_different_benchmarks():
    baseline = make_evaluation(0.4, 0.6, 0.5)
    current = make_evaluation(0.5, 0.8, 0.75)
    current["benchmark"] = []

    with pytest.raises(ValueError, match="benchmark"):
        compare_evaluations(baseline, current)
