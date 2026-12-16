import json

from fastapi.testclient import TestClient

from app.api import evaluation
from app.main import app

client = TestClient(app)


def create_artifact(directory, name, date, precision):
    artifact = {
        "schema_version": 1,
        "evaluated_at": date,
        "repository": "repo-a",
        "model": "model-a",
        "evaluation_k": 5,
        "candidate_limit": 25,
        "benchmark": [
            {"query": "JWT validation", "relevant_files": ["app/auth.py"]}
        ],
        "retrievers": {
            "keyword": {
                "metrics": {
                    "precision_at_k": precision,
                    "recall_at_k": 0.8,
                    "mrr": 0.9,
                }
            }
        },
    }

    (directory / name).write_text(
        json.dumps(artifact),
        encoding="utf-8",
    )


def test_evaluation_history_returns_saved_runs(tmp_path, monkeypatch):
    create_artifact(
        tmp_path,
        "retrieval-evaluation-1.json",
        "2026-12-15T12:00:00+00:00",
        0.4,
    )
    monkeypatch.setattr(evaluation, "ARTIFACT_DIRECTORY", tmp_path)

    response = client.get("/evaluation/history")

    assert response.status_code == 200
    assert response.json()["total_runs"] == 1


def test_evaluation_history_filters_repository(tmp_path, monkeypatch):
    create_artifact(
        tmp_path,
        "retrieval-evaluation-1.json",
        "2026-12-15T12:00:00+00:00",
        0.4,
    )
    monkeypatch.setattr(evaluation, "ARTIFACT_DIRECTORY", tmp_path)

    response = client.get(
        "/evaluation/history",
        params={"repository": "unknown"},
    )

    assert response.status_code == 200
    assert response.json()["total_runs"] == 0


def test_evaluation_compare_detects_improvement(tmp_path, monkeypatch):
    create_artifact(
        tmp_path,
        "retrieval-evaluation-1.json",
        "2026-12-15T12:00:00+00:00",
        0.4,
    )
    create_artifact(
        tmp_path,
        "retrieval-evaluation-2.json",
        "2026-12-16T12:00:00+00:00",
        0.6,
    )
    monkeypatch.setattr(evaluation, "ARTIFACT_DIRECTORY", tmp_path)

    response = client.get(
        "/evaluation/compare",
        params={"repository": "repo-a"},
    )

    assert response.status_code == 200
    assert (
        response.json()["comparisons"]["keyword"]["precision_at_k"]["status"]
        == "improved"
    )


def test_evaluation_compare_requires_two_runs(tmp_path, monkeypatch):
    monkeypatch.setattr(evaluation, "ARTIFACT_DIRECTORY", tmp_path)

    response = client.get(
        "/evaluation/compare",
        params={"repository": "repo-a"},
    )

    assert response.status_code == 404
