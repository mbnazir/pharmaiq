import os

os.environ.setdefault("PHARMAIQ_DATABASE_URL", "sqlite:///:memory:")
os.environ["PHARMAIQ_SECRET_KEY"] = "test-secret-key-that-is-at-least-32-characters"
os.environ["PHARMAIQ_CORS_ORIGINS"] = '["http://localhost:5173"]'
os.environ["PHARMAIQ_ENVIRONMENT"] = "test"

import pytest
from app.core.database import Base, engine
from app.core.rate_limit import RateLimitDecision, get_login_rate_limiter
from app.core.version import DB_REVISION
from app.main import create_app
from fastapi.testclient import TestClient
from sqlalchemy import text


@pytest.fixture(autouse=True)
def database():
    if os.environ.get("PHARMAIQ_TEST_POSTGRES_URL"):
        yield
        return
    Base.metadata.create_all(bind=engine)
    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL)"))
        connection.execute(
            text("INSERT INTO alembic_version (version_num) VALUES (:revision)"),
            {"revision": DB_REVISION},
        )
    yield
    Base.metadata.drop_all(bind=engine)
    with engine.begin() as connection:
        connection.execute(text("DROP TABLE alembic_version"))


@pytest.fixture
def rate_limiter():
    class FakeRateLimiter:
        def __init__(self):
            self.counts: dict[str, int] = {}
            self.attempts = 5

        def hit(self, key: str) -> RateLimitDecision:
            current = self.counts.get(key, 0) + 1
            self.counts[key] = current
            return RateLimitDecision(allowed=current <= self.attempts, retry_after_seconds=60)

        def reset(self, key: str) -> None:
            self.counts.pop(key, None)

    return FakeRateLimiter()


@pytest.fixture
def client(rate_limiter) -> TestClient:
    application = create_app()
    application.dependency_overrides[get_login_rate_limiter] = lambda: rate_limiter
    with TestClient(application) as test_client:
        yield test_client
