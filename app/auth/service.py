import asyncio

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.models import User
from app.core.security import hash_password, verify_password

# Verified against when the email is unknown, so response time doesn't reveal which accounts exist.
_DUMMY_HASH = hash_password("timing-equalizer-password")


async def create_user(db: AsyncSession, email: str, password: str) -> User:
    clean_email = email.strip().lower()
    hashed = await asyncio.to_thread(hash_password, password)
    user = User(email=clean_email, hashed_password=hashed)
    db.add(user)
    try:
        await db.commit()
        await db.refresh(user)
        return user
    except Exception:
        await db.rollback()
        raise


async def authenticate(db: AsyncSession, email: str, password: str) -> User | None:
    clean_email = email.strip().lower()
    result = await db.execute(select(User).where(User.email == clean_email))
    user = result.scalar_one_or_none()
    if user is None:
        await asyncio.to_thread(verify_password, password, _DUMMY_HASH)
        return None
    if await asyncio.to_thread(verify_password, password, user.hashed_password):
        return user
    return None
