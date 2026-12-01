import uuid

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.models import User
from app.core.db import get_db
from app.core.security import decode_access_token
from app.security.token_revocation import is_token_revoked


async def get_current_user(
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> User:
    cookie_token = request.cookies.get("access_token")

    if not cookie_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing authentication cookie",
        )

    token = cookie_token.removeprefix("Bearer ").strip()

    try:
        payload = decode_access_token(token)

        user_id = payload.get("sub")
        jti = payload.get("jti")

        if not isinstance(user_id, str) or not user_id:
            raise ValueError("Invalid user ID")

        if not isinstance(jti, str) or not jti:
            raise ValueError("Missing token ID")

        user_uuid = uuid.UUID(user_id)

    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication credentials",
        )

    if await is_token_revoked(jti):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has been revoked",
        )

    user = await db.get(User, user_uuid)

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User no longer exists",
        )

    return user
