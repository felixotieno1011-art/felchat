import time

from fastapi import HTTPException, status
from redis.exceptions import RedisError

from app.core.redis import get_redis


async def revoke_token(jti: str, expires_at: int) -> None:
    remaining = int(expires_at - time.time())

    if remaining <= 0:
        return

    try:
        redis = get_redis()
        await redis.setex(f"revoked:{jti}", remaining, "1")

    except RedisError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Token revocation service temporarily unavailable.",
        ) from exc


async def is_token_revoked(jti: str) -> bool:
    try:
        redis = get_redis()
        return bool(await redis.exists(f"revoked:{jti}"))

    except RedisError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Token revocation service temporarily unavailable.",
        ) from exc
