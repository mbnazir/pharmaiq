import os
from uuid import uuid4

import pytest
from app.core.rate_limit import RedisLoginRateLimiter

pytestmark = pytest.mark.integration


def redis_url() -> str:
    value = os.environ.get("PHARMAIQ_TEST_REDIS_URL")
    if not value:
        pytest.skip("PHARMAIQ_TEST_REDIS_URL is not configured")
    return value


def test_login_limit_is_shared_and_can_be_reset() -> None:
    redis = pytest.importorskip("redis")
    client = redis.Redis.from_url(redis_url(), decode_responses=True)
    key = f"pharmaiq:test:login:{uuid4()}"
    first_worker = RedisLoginRateLimiter(client, attempts=2, window_seconds=60)
    second_worker = RedisLoginRateLimiter(client, attempts=2, window_seconds=60)
    try:
        assert first_worker.hit(key).allowed is True
        assert second_worker.hit(key).allowed is True
        blocked = first_worker.hit(key)
        assert blocked.allowed is False
        assert 1 <= blocked.retry_after_seconds <= 60

        second_worker.reset(key)
        assert first_worker.hit(key).allowed is True
    finally:
        client.delete(key)
