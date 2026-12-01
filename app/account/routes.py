from fastapi import APIRouter, Depends
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.account.models import Activity
from app.auth.dependencies import get_current_user
from app.auth.models import User
from app.core.db import get_db

router = APIRouter(prefix="/account", tags=["account"])


@router.get("/summary")
async def summary(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    counts = dict(
        (
            await db.execute(
                select(Activity.kind, func.count())
                .where(Activity.user_id == user.id)
                .group_by(Activity.kind)
            )
        ).all()
    )
    recent = (
        await db.execute(
            select(Activity)
            .where(Activity.user_id == user.id)
            .order_by(Activity.created_at.desc())
            .limit(10)
        )
    ).scalars().all()
    return {
        "email": user.email,
        "member_since": user.created_at,
        "counts": counts,
        "recent": [
            {"kind": r.kind, "title": r.title, "created_at": r.created_at} for r in recent
        ],
    }


@router.delete("/history")
async def clear_history(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    await db.execute(delete(Activity).where(Activity.user_id == user.id))
    await db.commit()
    return {"message": "History deleted"}
