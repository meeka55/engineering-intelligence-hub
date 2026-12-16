from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.main import app
from app.storage.sqlite import (
    get_repository_chunks,
    get_repository_summary,
)

client = TestClient(app)


def test_ingestion_endpoint_processes_and_persists_repository(
    tmp_path,
    monkeypatch,
):
    repository = tmp_path / "sample-project"
    repository.mkdir()

    (repository / "app.py").write_text(
        "def hello():\n    return 'world'\n",
        encoding="utf-8",
    )

    database = tmp_path / "data" / "test.db"

    monkeypatch.setattr(get_settings(), "repository_root", tmp_path)
    monkeypatch.setattr(get_settings(), "database_path", database)

    response = client.post("/repositories/sample-project/ingest")

    assert response.status_code == 200

    data = response.json()

    assert data["repository"] == "sample-project"
    assert data["status"] == "completed"
    assert data["total_files"] == 1
    assert data["total_chunks"] == 1
    assert data["chunks"][0]["path"] == "app.py"
    assert data["storage"]["status"] == "persisted"

    summary = get_repository_summary(database, "sample-project")
    chunks = get_repository_chunks(database, "sample-project")

    assert summary is not None
    assert summary["total_files"] == 1
    assert summary["total_chunks"] == 1
    assert len(chunks) == 1
    assert chunks[0]["symbol_name"] == "hello"


def test_ingestion_endpoint_rejects_missing_repository(
    tmp_path,
    monkeypatch,
):
    monkeypatch.setattr(
        get_settings(),
        "repository_root",
        tmp_path,
    )

    response = client.post("/repositories/missing-project/ingest")

    assert response.status_code == 404


def test_ingestion_endpoint_rejects_invalid_repository_name():
    response = client.post("/repositories/invalid%20name/ingest")

    assert response.status_code == 400


def test_ingestion_endpoint_rejects_path_traversal():
    response = client.post("/repositories/%2E%2E/ingest")

    assert response.status_code in {400, 404, 422}


def test_ingestion_endpoint_rejects_symbolic_link_repository(
    tmp_path,
    monkeypatch,
):
    outside_repository = tmp_path / "outside"
    outside_repository.mkdir()

    workspace = tmp_path / "workspace"
    workspace.mkdir()

    link = workspace / "linked-project"

    try:
        link.symlink_to(outside_repository, target_is_directory=True)
    except (OSError, NotImplementedError):
        return

    monkeypatch.setattr(
        get_settings(),
        "repository_root",
        workspace,
    )

    response = client.post("/repositories/linked-project/ingest")

    assert response.status_code == 400
