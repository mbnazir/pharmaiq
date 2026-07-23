from app.core.database import engine
from app.core.version import APP_VERSION
from fastapi.testclient import TestClient
from sqlalchemy import text


def test_health(client: TestClient) -> None:
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["service"] == "pharmaiq-api"
    assert body["version"] == APP_VERSION


def test_readiness_checks_database(client: TestClient) -> None:
    response = client.get("/api/v1/ready")
    assert response.status_code == 200
    assert response.json()["status"] == "ready"


def test_unknown_endpoint_returns_404(client: TestClient) -> None:
    assert client.get("/api/v1/not-found").status_code == 404


def test_readiness_rejects_outdated_database(client: TestClient) -> None:
    with engine.begin() as connection:
        connection.execute(text("UPDATE alembic_version SET version_num = 'outdated'"))

    response = client.get("/api/v1/ready")

    assert response.status_code == 503
    assert response.json()["detail"] == "Database migration is not current"
