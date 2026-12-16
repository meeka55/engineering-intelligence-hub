from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.main import app

client = TestClient(app)


def test_search_endpoint_returns_relevant_chunks(tmp_path, monkeypatch):
    repository = tmp_path / "search-project"
    repository.mkdir()

    (repository / "auth.py").write_text(
        "def authenticate_user(token):\n"
        "    verified = validate_jwt(token)\n"
        "    return verified\n",
        encoding="utf-8",
    )

    monkeypatch.setattr(get_settings(), "repository_root", tmp_path)
    monkeypatch.setattr(
        get_settings(),
        "database_path",
        tmp_path / "data" / "test.db",
    )

    ingestion = client.post("/repositories/search-project/ingest")
    assert ingestion.status_code == 200

    response = client.get(
        "/repositories/search-project/search",
        params={"q": "authenticate JWT"},
    )

    assert response.status_code == 200

    data = response.json()
    assert data["repository"] == "search-project"
    assert data["query"] == "authenticate JWT"
    assert data["total_results"] >= 1
    assert data["results"][0]["symbol_name"] == "authenticate_user"
    assert data["results"][0]["path"] == "auth.py"


def test_search_endpoint_returns_404_for_unknown_repository(
    tmp_path,
    monkeypatch,
):
    monkeypatch.setattr(
        get_settings(),
        "database_path",
        tmp_path / "test.db",
    )

    response = client.get(
        "/repositories/unknown-project/search",
        params={"q": "authentication"},
    )

    assert response.status_code == 404


def test_search_endpoint_requires_query(tmp_path, monkeypatch):
    monkeypatch.setattr(
        get_settings(),
        "database_path",
        tmp_path / "test.db",
    )

    response = client.get(
        "/repositories/search-project/search",
    )

    assert response.status_code == 422


def test_search_endpoint_rejects_invalid_limit(tmp_path, monkeypatch):
    monkeypatch.setattr(
        get_settings(),
        "database_path",
        tmp_path / "test.db",
    )

    response = client.get(
        "/repositories/search-project/search",
        params={"q": "authentication", "limit": 101},
    )

    assert response.status_code == 422
