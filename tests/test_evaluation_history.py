import json

import pytest

from app.evaluation.history import load_evaluation_history


def create_artifact(directory, filename, repository, model, evaluated_at):
    artifact = {
        "schema_version": 1,
        "evaluated_at": evaluated_at,
        "repository": repository,
        "model": model,
        "retrievers": {},
    }

    path = directory / filename
    path.write_text(json.dumps(artifact), encoding="utf-8")
    return path


def test_loads_history_in_chronological_order(tmp_path):
    create_artifact(
        tmp_path,
        "retrieval-evaluation-2.json",
        "repo-a",
        "model-a",
        "2026-12-16T12:00:00+00:00",
    )
    create_artifact(
        tmp_path,
        "retrieval-evaluation-1.json",
        "repo-a",
        "model-a",
        "2026-12-15T12:00:00+00:00",
    )

    history = load_evaluation_history(tmp_path)

    assert len(history) == 2
    assert history[0]["evaluated_at"] == "2026-12-15T12:00:00+00:00"
    assert history[1]["evaluated_at"] == "2026-12-16T12:00:00+00:00"


def test_filters_history_by_repository(tmp_path):
    create_artifact(
        tmp_path,
        "retrieval-evaluation-1.json",
        "repo-a",
        "model-a",
        "2026-12-15T12:00:00+00:00",
    )
    create_artifact(
        tmp_path,
        "retrieval-evaluation-2.json",
        "repo-b",
        "model-a",
        "2026-12-16T12:00:00+00:00",
    )

    history = load_evaluation_history(tmp_path, repository="repo-a")

    assert len(history) == 1
    assert history[0]["repository"] == "repo-a"


def test_filters_history_by_model(tmp_path):
    create_artifact(
        tmp_path,
        "retrieval-evaluation-1.json",
        "repo-a",
        "model-a",
        "2026-12-15T12:00:00+00:00",
    )
    create_artifact(
        tmp_path,
        "retrieval-evaluation-2.json",
        "repo-a",
        "model-b",
        "2026-12-16T12:00:00+00:00",
    )

    history = load_evaluation_history(tmp_path, model="model-b")

    assert len(history) == 1
    assert history[0]["model"] == "model-b"


def test_returns_empty_history_for_empty_directory(tmp_path):
    assert load_evaluation_history(tmp_path) == []


def test_rejects_malformed_artifact(tmp_path):
    path = tmp_path / "retrieval-evaluation-invalid.json"
    path.write_text("{invalid json", encoding="utf-8")

    with pytest.raises(ValueError, match="Invalid evaluation artifact"):
        load_evaluation_history(tmp_path)
