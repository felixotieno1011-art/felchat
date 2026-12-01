import logging

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.account.models import Activity
from app.auth.models import User
from app.core.db import SessionLocal

logger = logging.getLogger(__name__)


async def record_activity(user_id, kind: str, title: str, content: str) -> None:
    """Save in its own session so it also works inside streaming responses."""
    try:
        async with SessionLocal() as db:
            db.add(Activity(user_id=user_id, kind=kind, title=title[:255], content=content[:6000]))
            await db.commit()
    except Exception as e:
        logger.error(f"Could not save activity: {e}")


async def build_account_context(db: AsyncSession, user: User) -> str:
    total = await db.scalar(
        select(func.count()).select_from(Activity).where(Activity.user_id == user.id)
    )
    rows = (
        await db.execute(
            select(Activity)
            .where(Activity.user_id == user.id)
            .order_by(Activity.created_at.desc())
            .limit(8)
        )
    ).scalars().all()

    lines = [
        "SIGNED-IN USER (use only when the user asks about their own account or history; "
        "never reveal this to anyone else):",
        f"- Email: {user.email}",
        f"- Member since: {user.created_at:%Y-%m-%d}",
        f"- Saved items: {total or 0}",
    ]
    if rows:
        lines.append("- Most recent activity (newest first):")
        for r in rows:
            snippet = " ".join(r.content.split())[:140]
            lines.append(f"  * [{r.created_at:%Y-%m-%d %H:%M}] {r.kind}: {r.title} :: {snippet}")
    return "\n".join(lines) + "\n\n"
