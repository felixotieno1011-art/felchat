import asyncio
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException
from redis.exceptions import RedisError

from app.security import token_revocation


def test_revoke_token_stores_jti_until_expiry(monkeypatch):
    mock_redis = AsyncMock()
    monkeypatch.setattr(
        token_revocation, "get_redis", lambda: mock_redis
    )
    monkeypatch.setattr(token_revocation.time, "time", lambda: 1000)

    asyncio.run(token_revocation.revoke_token("token-123", 1120))

    mock_redis.setex.assert_awaited_once_with(
        "revoked:token-123", 120, "1"
    )


def test_expired_token_is_not_stored(monkeypatch):
    mock_redis = AsyncMock()
    monkeypatch.setattr(
        token_revocation, "get_redis", lambda: mock_redis
    )
    monkeypatch.setattr(token_revocation.time, "time", lambda: 1000)

    asyncio.run(token_revocation.revoke_token("token-123", 900))

    mock_redis.setex.assert_not_awaited()


def test_revoked_token_is_detected(monkeypatch):
    mock_redis = AsyncMock()
    mock_redis.exists.return_value = 1

    monkeypatch.setattr(
        token_revocation, "get_redis", lambda: mock_redis
    )

    result = asyncio.run(
        token_revocation.is_token_revoked("token-123")
    )

    assert result is True
    mock_redis.exists.assert_awaited_once_with("revoked:token-123")


def test_active_token_is_not_revoked(monkeypatch):
    mock_redis = AsyncMock()
    mock_redis.exists.return_value = 0

    monkeypatch.setattr(
        token_revocation, "get_redis", lambda: mock_redis
    )

    result = asyncio.run(
        token_revocation.is_token_revoked("token-123")
    )

    assert result is False


def test_revoke_token_redis_failure_returns_503(monkeypatch):
    mock_redis = AsyncMock()
    mock_redis.setex.side_effect = RedisError("Redis unavailable")
    monkeypatch.setattr(token_revocation.time, "time", lambda: 1000)

    monkeypatch.setattr(
        token_revocation, "get_redis", lambda: mock_redis
    )

    with pytest.raises(HTTPException) as exc:
        asyncio.run(
            token_revocation.revoke_token("token-123", 1120)
        )

    assert exc.value.status_code == 503


def test_revocation_check_redis_failure_returns_503(monkeypatch):
    mock_redis = AsyncMock()
    mock_redis.exists.side_effect = RedisError("Redis unavailable")

    monkeypatch.setattr(
        token_revocation, "get_redis", lambda: mock_redis
    )

    with pytest.raises(HTTPException) as exc:
        asyncio.run(
            token_revocation.is_token_revoked("token-123")
        )

    assert exc.value.status_code == 503
