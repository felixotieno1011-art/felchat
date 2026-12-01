import asyncio
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException, Request, Response

from app.auth import routes


def make_request():
    return Request({
        "type": "http",
        "method": "POST",
        "path": "/auth/logout",
        "headers": [
            (b"cookie", b"access_token=Bearer%20test-token")
        ],
        "query_string": b"",
    })


def test_logout_revokes_token_and_deletes_cookie(monkeypatch):
    revoke_mock = AsyncMock()

    monkeypatch.setattr(
        routes,
        "decode_access_token",
        lambda token: {"jti": "token-123", "exp": 2000000000},
    )
    monkeypatch.setattr(routes, "revoke_token", revoke_mock)

    response = Response()

    result = asyncio.run(
        routes.logout(make_request(), response, current_user=object())
    )

    assert result == {"message": "Logged out"}
    revoke_mock.assert_awaited_once_with("token-123", 2000000000)
    assert "access_token" in response.headers.get("set-cookie", "")
    assert "Max-Age=0" in response.headers.get("set-cookie", "")


def test_logout_rejects_invalid_token_claims(monkeypatch):
    monkeypatch.setattr(
        routes,
        "decode_access_token",
        lambda token: {"jti": "", "exp": 2000000000},
    )

    response = Response()

    with pytest.raises(HTTPException) as exc:
        asyncio.run(
            routes.logout(make_request(), response, current_user=object())
        )

    assert exc.value.status_code == 401
    assert "set-cookie" not in response.headers


def test_logout_does_not_claim_success_when_revocation_fails(monkeypatch):
    async def fail_revoke(jti, expires_at):
        raise HTTPException(status_code=503, detail="Redis unavailable")

    monkeypatch.setattr(
        routes,
        "decode_access_token",
        lambda token: {"jti": "token-123", "exp": 2000000000},
    )
    monkeypatch.setattr(routes, "revoke_token", fail_revoke)

    response = Response()

    with pytest.raises(HTTPException) as exc:
        asyncio.run(
            routes.logout(make_request(), response, current_user=object())
        )

    assert exc.value.status_code == 503
    assert "set-cookie" not in response.headers
