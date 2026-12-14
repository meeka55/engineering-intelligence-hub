from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_root_endpoint():
    response = client.get("/")

    assert response.status_code == 200
    assert response.json()["status"] == "running"
    assert response.json()["version"] == "0.1.0"


def test_health_endpoint():
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "healthy"
    assert response.json()["application"] == "Engineering Intelligence Hub"
    assert response.json()["environment"] == "development"


def test_health_response_does_not_expose_secrets():
    response = client.get("/health")

    assert "password" not in response.text.lower()
    assert "secret" not in response.text.lower()
    assert "token" not in response.text.lower()
