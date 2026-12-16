import json
from datetime import datetime

from app.evaluation.artifacts import save_evaluation_artifact


def sample_report():
    return {
        "repository": "enterprise-sso-iam-lab",
        "model": "test-model",
        "evaluation_k": 5,
        "candidate_limit": 25,
        "retrievers": {
            "keyword": {
                "total_queries": 1,
                "precision_at_k": 0.4,
                "recall_at_k": 0.8,
                "mrr": 1.0,
                "query_results": [],
            }
        },
    }


def test_saves_reproducible_evaluation_artifact(tmp_path):
    benchmark = [
        {
            "query": "Where is JWT validation implemented?",
            "relevant_files": ["app/security.py"],
        }
    ]

    path = save_evaluation_artifact(
        sample_report(),
        benchmark,
        tmp_path,
    )

    artifact = json.loads(path.read_text(encoding="utf-8"))

    assert path.exists()
    assert path.suffix == ".json"
    assert artifact["schema_version"] == 1
    assert artifact["repository"] == "enterprise-sso-iam-lab"
    assert artifact["model"] == "test-model"
    assert artifact["evaluation_k"] == 5
    assert artifact["candidate_limit"] == 25
    assert artifact["benchmark"] == benchmark
    assert artifact["retrievers"] == sample_report()["retrievers"]
    assert datetime.fromisoformat(artifact["evaluated_at"]).tzinfo is not None


def test_preserves_multiple_evaluation_runs(tmp_path):
    first = save_evaluation_artifact(sample_report(), [], tmp_path)
    second = save_evaluation_artifact(sample_report(), [], tmp_path)

    assert first != second
    assert first.exists()
    assert second.exists()
    assert len(list(tmp_path.glob("retrieval-evaluation-*.json"))) == 2
