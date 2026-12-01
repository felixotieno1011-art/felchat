import asyncio
import uuid
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException, Request

from app.auth import dependencies


def make_request():
    return Request({
        "type": "http",
        "method": "GET",
        "path": "/",
        "headers": [(b"cookie", b"access_token=Bearer%20test-token")],
        "query_string": b"",
    })


def test_active_token_is_accepted(monkeypatch):
    user_id = str(uuid.uuid4())
    mock_user = object()
    mock_db = AsyncMock()
    mock_db.get.return_value = mock_user

    monkeypatch.setattr(
        dependencies,
        "decode_access_token",
        lambda token: {"sub": user_id, "jti": "active-token"},
    )
    monkeypatch.setattr(
        dependencies,
        "is_token_revoked",
        AsyncMock(return_value=False),
    )

    result = asyncio.run(
        dependencies.get_current_user(make_request(), db=mock_db)
    )

    assert result is mock_user
    mock_db.get.assert_awaited_once()


def test_revoked_token_is_rejected(monkeypatch):
    user_id = str(uuid.uuid4())
    mock_db = AsyncMock()

    monkeypatch.setattr(
        dependencies,
        "decode_access_token",
        lambda token: {"sub": user_id, "jti": "revoked-token"},
    )
    monkeypatch.setattr(
        dependencies,
        "is_token_revoked",
        AsyncMock(return_value=True),
    )

    with pytest.raises(HTTPException) as exc:
        asyncio.run(
            dependencies.get_current_user(make_request(), db=mock_db)
        )

    assert exc.value.status_code == 401
    mock_db.get.assert_not_awaited()


def test_missing_jti_is_rejected(monkeypatch):
    monkeypatch.setattr(
        dependencies,
        "decode_access_token",
        lambda token: {"sub": str(uuid.uuid4())},
    )

    with pytest.raises(HTTPException) as exc:
        asyncio.run(
            dependencies.get_current_user(
                make_request(),
                db=AsyncMock(),
            )
        )

    assert exc.value.status_code == 401


def test_revocation_service_failure_returns_503(monkeypatch):
    user_id = str(uuid.uuid4())
    mock_db = AsyncMock()

    monkeypatch.setattr(
        dependencies,
        "decode_access_token",
        lambda token: {"sub": user_id, "jti": "active-token"},
    )

    async def fail_check(jti):
        raise HTTPException(
            status_code=503,
            detail="Token revocation service temporarily unavailable.",
        )

    monkeypatch.setattr(
        dependencies,
        "is_token_revoked",
        fail_check,
    )

    with pytest.raises(HTTPException) as exc:
        asyncio.run(
            dependencies.get_current_user(make_request(), db=mock_db)
        )

    assert exc.value.status_code == 503
    mock_db.get.assert_not_awaited()
