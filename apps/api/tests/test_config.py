import pytest
from app.core.config import Settings
from pydantic import ValidationError


def test_legacy_environment_variable_activates_production_validation(monkeypatch) -> None:
    monkeypatch.delenv("PHARMAIQ_ENVIRONMENT")
    monkeypatch.setenv("PHARMAIQ_ENV", "production")
    monkeypatch.setenv("PHARMAIQ_DATABASE_URL", "postgresql+psycopg://user:pass@db/pharmaiq")
    monkeypatch.setenv("PHARMAIQ_SECRET_KEY", "a-production-secret-that-is-long-and-random-123")
    monkeypatch.setenv("PHARMAIQ_CORS_ORIGINS", "https://pharmaiq.example")
    monkeypatch.setenv("PHARMAIQ_REQUIRE_DEVICE_AUTH", "true")

    settings = Settings(_env_file=None)

    assert settings.environment == "production"


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("PHARMAIQ_DATABASE_URL", "sqlite:///production.db"),
        ("PHARMAIQ_SECRET_KEY", "development-only-secret-key-change-me"),
        ("PHARMAIQ_CORS_ORIGINS", "*"),
        ("PHARMAIQ_REQUIRE_DEVICE_AUTH", "false"),
    ],
)
def test_insecure_production_configuration_is_rejected(monkeypatch, name: str, value: str) -> None:
    monkeypatch.setenv("PHARMAIQ_ENVIRONMENT", "production")
    monkeypatch.setenv("PHARMAIQ_DATABASE_URL", "postgresql+psycopg://user:pass@db/pharmaiq")
    monkeypatch.setenv("PHARMAIQ_SECRET_KEY", "a-production-secret-that-is-long-and-random-123")
    monkeypatch.setenv("PHARMAIQ_CORS_ORIGINS", "https://pharmaiq.example")
    monkeypatch.setenv("PHARMAIQ_REQUIRE_DEVICE_AUTH", "true")
    monkeypatch.setenv(name, value)

    with pytest.raises(ValidationError):
        Settings(_env_file=None)
