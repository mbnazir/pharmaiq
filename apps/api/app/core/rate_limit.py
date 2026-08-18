import hashlib
import ipaddress
from dataclasses import dataclass
from functools import lru_cache
from typing import Protocol

from fastapi import Request

from app.core.config import get_settings

LOGIN_LIMIT_SCRIPT = """
local current = redis.call('INCR', KEYS[1])
if current == 1 then
  redis.call('EXPIRE', KEYS[1], ARGV[1])
end
local ttl = redis.call('TTL', KEYS[1])
return {current, ttl}
"""


@dataclass(frozen=True)
class RateLimitDecision:
    allowed: bool
    retry_after_seconds: int


class RateLimiterUnavailable(RuntimeError):
    pass


class LoginRateLimiter(Protocol):
    def hit(self, key: str) -> RateLimitDecision: ...

    def reset(self, key: str) -> None: ...


class RedisClient(Protocol):
    def eval(self, script: str, numkeys: int, *values: object) -> list[int]: ...

    def delete(self, key: str) -> int: ...


class RedisLoginRateLimiter:
    def __init__(self, client: RedisClient, *, attempts: int, window_seconds: int) -> None:
        self.client = client
        self.attempts = attempts
        self.window_seconds = window_seconds

    def hit(self, key: str) -> RateLimitDecision:
        try:
            current, ttl = self.client.eval(
                LOGIN_LIMIT_SCRIPT,
                1,
                key,
                self.window_seconds,
            )
        except Exception as exc:
            raise RateLimiterUnavailable("Login throttling is unavailable") from exc
        retry_after = max(int(ttl), 1)
        return RateLimitDecision(
            allowed=int(current) <= self.attempts,
            retry_after_seconds=retry_after,
        )

    def reset(self, key: str) -> None:
        try:
            self.client.delete(key)
        except Exception as exc:
            raise RateLimiterUnavailable("Login throttling is unavailable") from exc


@lru_cache
def get_login_rate_limiter() -> LoginRateLimiter:
    import redis

    settings = get_settings()
    client = redis.Redis.from_url(
        settings.redis_url,
        socket_connect_timeout=settings.redis_socket_timeout_seconds,
        socket_timeout=settings.redis_socket_timeout_seconds,
        decode_responses=True,
    )
    return RedisLoginRateLimiter(
        client,
        attempts=settings.login_rate_limit_attempts,
        window_seconds=settings.login_rate_limit_window_seconds,
    )


def resolve_client_ip(request: Request) -> str:
    peer = request.client.host if request.client else "unknown"
    settings = get_settings()
    try:
        peer_address = ipaddress.ip_address(peer)
        trusted = any(
            peer_address in ipaddress.ip_network(cidr, strict=False)
            for cidr in settings.trusted_proxy_cidrs
        )
    except ValueError:
        trusted = False
    if trusted:
        forwarded = request.headers.get("X-Forwarded-For", "")
        candidate = forwarded.split(",", maxsplit=1)[0].strip()
        try:
            return str(ipaddress.ip_address(candidate))
        except ValueError:
            pass
    return peer


def login_throttle_key(*, tenant_slug: str, email: str, client_ip: str) -> str:
    normalized = f"{tenant_slug.lower()}|{email.lower()}|{client_ip}"
    digest = hashlib.sha256(normalized.encode("utf-8")).hexdigest()
    return f"pharmaiq:login:{digest}"
