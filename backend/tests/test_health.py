from sqlalchemy.exc import SQLAlchemyError

from app import main


def test_health_reports_database_available_and_keeps_existing_fields(client):
    response = client.get("/api/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["database_available"] is True
    assert "auth_mode" in body
    assert "ai_configured" in body
    assert "adzuna_configured" in body


def test_health_returns_unavailable_when_database_connection_fails(client, monkeypatch):
    class UnavailableEngine:
        def connect(self):
            raise SQLAlchemyError("database credentials must not be returned")

    monkeypatch.setattr(main, "engine", UnavailableEngine())
    response = client.get("/api/health")

    assert response.status_code == 503
    body = response.json()
    assert body["status"] == "unavailable"
    assert body["database_available"] is False
    assert "auth_mode" in body
    assert "ai_configured" in body
    assert "adzuna_configured" in body
    assert "credentials" not in response.text
