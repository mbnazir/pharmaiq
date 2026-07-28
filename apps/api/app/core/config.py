import ipaddress
import json
from functools import lru_cache
from typing import Annotated, Literal, Self

from pydantic import AliasChoices, Field, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

DEVELOPMENT_SECRET = "development-only-secret-key-change-me"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_prefix="PHARMAIQ_", case_sensitive=False, extra="ignore"
    )

    environment: Literal["development", "test", "staging", "production"] = Field(
        default="development",
        validation_alias=AliasChoices("PHARMAIQ_ENVIRONMENT", "PHARMAIQ_ENV"),
    )
    database_url: str = "sqlite:///./pharmaiq.db"
    redis_url: str = "redis://localhost:6379/0"
    secret_key: str = Field(default=DEVELOPMENT_SECRET, min_length=32)
    access_token_minutes: int = Field(default=15, ge=5, le=60)
    refresh_token_days: int = Field(default=7, ge=1, le=30)
    token_issuer: str = "pharmaiq-api"
    token_audience: str = "pharmaiq-clients"
    require_device_auth: bool = False
    device_credential_days: int = Field(default=180, ge=1, le=365)
    login_rate_limit_attempts: int = Field(default=5, ge=3, le=20)
    login_rate_limit_window_seconds: int = Field(default=300, ge=60, le=3600)
    redis_socket_timeout_seconds: float = Field(default=1.0, ge=0.1, le=5.0)
    trusted_proxy_cidrs: Annotated[list[str], NoDecode] = []
    telemetry_service_name: str = "pharmaiq-api"
    cors_origins: Annotated[list[str], NoDecode] = ["http://localhost:5173"]

    @field_validator("cors_origins", "trusted_proxy_cidrs", mode="before")
    @classmethod
    def parse_list(cls, value: object) -> object:
        if isinstance(value, str):
            if value.startswith("["):
                return json.loads(value)
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value

    @field_validator("trusted_proxy_cidrs")
    @classmethod
    def validate_proxy_cidrs(cls, values: list[str]) -> list[str]:
        for value in values:
            ipaddress.ip_network(value, strict=False)
        return values

    @model_validator(mode="after")
    def validate_production_settings(self) -> Self:
        if self.environment != "production":
            return self
        if self.secret_key in {DEVELOPMENT_SECRET, "replace-with-at-least-32-random-characters"}:
            raise ValueError("PHARMAIQ_SECRET_KEY must be replaced in production")
        if self.database_url.startswith("sqlite"):
            raise ValueError("SQLite is not supported as the production system of record")
        if not self.require_device_auth:
            raise ValueError("PHARMAIQ_REQUIRE_DEVICE_AUTH must be enabled in production")
        if not self.cors_origins or any(
            origin == "*" or not origin.startswith("https://") for origin in self.cors_origins
        ):
            raise ValueError("Production CORS origins must be explicit HTTPS origins")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
