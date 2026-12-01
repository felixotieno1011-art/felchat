import asyncio
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException
from redis.exceptions import RedisError

from app.security import ratelimit


def test_request_within_rate_limit(monkeypatch):
    mock_redis = AsyncMock()
    mock_redis.eval.return_value = 1

    monkeypatch.setattr(ratelimit, "get_redis", lambda: mock_redis)

    asyncio.run(
        ratelimit.check_rate_limit("user-123", limit=20, window=60)
    )

    mock_redis.eval.assert_awaited_once_with(
        ratelimit.LUA_SCRIPT,
        1,
        "ratelimit:user-123",
        60,
    )


def test_request_exceeding_rate_limit(monkeypatch):
    mock_redis = AsyncMock()
    mock_redis.eval.return_value = 21

    monkeypatch.setattr(ratelimit, "get_redis", lambda: mock_redis)

    with pytest.raises(HTTPException) as exc:
        asyncio.run(
            ratelimit.check_rate_limit("user-123", limit=20, window=60)
        )

    assert exc.value.status_code == 429
    assert "Rate limit exceeded" in exc.value.detail


def test_redis_failure_returns_503(monkeypatch):
    mock_redis = AsyncMock()
    mock_redis.eval.side_effect = RedisError("Redis unavailable")

    monkeypatch.setattr(ratelimit, "get_redis", lambda: mock_redis)

    with pytest.raises(HTTPException) as exc:
        asyncio.run(
            ratelimit.check_rate_limit("user-123", limit=20, window=60)
        )

    assert exc.value.status_code == 503
    assert "temporarily unavailable" in exc.value.detail


def test_rate_limit_allows_exact_limit(monkeypatch):
    mock_redis = AsyncMock()
    mock_redis.eval.return_value = 20

    monkeypatch.setattr(ratelimit, "get_redis", lambda: mock_redis)

    asyncio.run(
        ratelimit.check_rate_limit("user-123", limit=20, window=60)
    )
