import pytest
from app.core import rate_limit
from app.core.rate_limit import (
    RateLimiterUnavailable,
    RedisLoginRateLimiter,
    login_throttle_key,
    resolve_client_ip,
)
from fastapi import Request


class FakeRedis:
    def __init__(self) -> None:
        self.values: dict[str, int] = {}

    def eval(self, script: str, numkeys: int, *values: object) -> list[int]:
        assert script
        assert numkeys == 1
        key = str(values[0])
        self.values[key] = self.values.get(key, 0) + 1
        return [self.values[key], int(values[1])]

    def delete(self, key: str) -> int:
        return int(self.values.pop(key, None) is not None)


def test_redis_login_limiter_enforces_and_resets_window() -> None:
    limiter = RedisLoginRateLimiter(FakeRedis(), attempts=2, window_seconds=60)

    assert limiter.hit("login-key").allowed
    assert limiter.hit("login-key").allowed
    rejected = limiter.hit("login-key")
    assert not rejected.allowed
    assert rejected.retry_after_seconds == 60

    limiter.reset("login-key")
    assert limiter.hit("login-key").allowed


def test_redis_failure_fails_closed() -> None:
    class BrokenRedis(FakeRedis):
        def eval(self, script: str, numkeys: int, *values: object) -> list[int]:
            raise ConnectionError("unavailable")

    limiter = RedisLoginRateLimiter(BrokenRedis(), attempts=2, window_seconds=60)

    with pytest.raises(RateLimiterUnavailable):
        limiter.hit("login-key")


def request_from(peer: str, forwarded_for: str) -> Request:
    return Request(
        {
            "type": "http",
            "client": (peer, 50000),
            "headers": [(b"x-forwarded-for", forwarded_for.encode("ascii"))],
        }
    )


def test_forwarded_ip_is_only_used_for_trusted_proxy(monkeypatch) -> None:
    class Settings:
        trusted_proxy_cidrs = ["10.0.0.0/8"]

    monkeypatch.setattr(rate_limit, "get_settings", lambda: Settings())

    assert resolve_client_ip(request_from("10.1.2.3", "198.51.100.7, 10.1.2.3")) == "198.51.100.7"
    assert resolve_client_ip(request_from("203.0.113.9", "198.51.100.7")) == "203.0.113.9"


def test_login_key_normalizes_account_case() -> None:
    first = login_throttle_key(
        tenant_slug="Demo",
        email="Admin@Demo.pk",
        client_ip="198.51.100.7",
    )
    second = login_throttle_key(
        tenant_slug="demo",
        email="admin@demo.pk",
        client_ip="198.51.100.7",
    )

    assert first == second
