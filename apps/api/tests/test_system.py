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
    response = client.get("/api/v1/not-found")
    assert response.status_code == 404
    assert response.headers["content-type"].startswith("application/problem+json")
    assert response.json()["status"] == 404


def test_traceparent_is_propagated_with_a_new_span(client: TestClient) -> None:
    trace_id = "4bf92f3577b34da6a3ce929d0e0e4736"
    response = client.get(
        "/api/v1/health",
        headers={"traceparent": f"00-{trace_id}-00f067aa0ba902b7-01"},
    )

    returned = response.headers["traceparent"]
    assert returned.startswith(f"00-{trace_id}-")
    assert returned.endswith("-01")
    assert returned != f"00-{trace_id}-00f067aa0ba902b7-01"


def test_forbidden_traceparent_version_is_replaced(client: TestClient) -> None:
    trace_id = "4bf92f3577b34da6a3ce929d0e0e4736"
    response = client.get(
        "/api/v1/health",
        headers={"traceparent": f"ff-{trace_id}-00f067aa0ba902b7-01"},
    )

    assert not response.headers["traceparent"].startswith(f"00-{trace_id}-")


def test_readiness_rejects_outdated_database(client: TestClient) -> None:
    with engine.begin() as connection:
        connection.execute(text("UPDATE alembic_version SET version_num = 'outdated'"))

    response = client.get("/api/v1/ready")

    assert response.status_code == 503
    assert response.json()["detail"] == "Database migration is not current"
