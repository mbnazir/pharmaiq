import os

os.environ["PHARMAIQ_DATABASE_URL"] = "sqlite:///:memory:"
os.environ["PHARMAIQ_SECRET_KEY"] = "test-secret-key-that-is-at-least-32-characters"
os.environ["PHARMAIQ_CORS_ORIGINS"] = '["http://localhost:5173"]'

import pytest
from app.core.database import Base, engine
from app.core.version import DB_REVISION
from app.main import create_app
from fastapi.testclient import TestClient
from sqlalchemy import text


@pytest.fixture(autouse=True)
def database():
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
def client() -> TestClient:
    with TestClient(create_app()) as test_client:
        yield test_client
