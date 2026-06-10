from datetime import date, timedelta, timezone
from datetime import datetime

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from api.auth import get_tg_user
from api.routers.vocab import _get_session
from db.models import FeatureEvent, User
from db.session import async_session_maker

router = APIRouter(prefix="/progress", tags=["progress"])


async def _get_user(tg: dict = Depends(get_tg_user), session: AsyncSession = Depends(_get_session)) -> User:
    user = await session.get(User, tg["id"])
    if not user:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="User not found")
    return user


class XpDay(BaseModel):
    date: str
    xp: int


class ProgressOut(BaseModel):
    level: str
    xp: int
    streak: int
    checkin_streak: int
    subscription: str
    word_count: int
    due_count: int
    weak_topics: list[str]
    xp_history: list[XpDay]


@router.get("", response_model=ProgressOut)
async def get_progress(user: User = Depends(_get_user), session: AsyncSession = Depends(_get_session)):
    from db.models import Word
    from datetime import timezone

    now = datetime.now(timezone.utc)

    word_count = (await session.execute(
        select(func.count()).select_from(Word).where(Word.user_id == user.id)
    )).scalar() or 0

    due_count = (await session.execute(
        select(func.count()).select_from(Word)
        .where(Word.user_id == user.id)
        .where((Word.next_review == None) | (Word.next_review <= now))
    )).scalar() or 0

    # XP per day for last 14 days from activity_log
    xp_history: list[XpDay] = []
    activity = user.activity_log or {}
    today = date.today()
    for i in range(13, -1, -1):
        day = today - timedelta(days=i)
        key = f"xp_{day.isoformat()}"
        xp_history.append(XpDay(date=day.isoformat(), xp=activity.get(key, 0)))

    return ProgressOut(
        level=user.level,
        xp=user.xp,
        streak=user.streak,
        checkin_streak=user.checkin_streak or 0,
        subscription=user.subscription,
        word_count=word_count,
        due_count=due_count,
        weak_topics=user.weak_topics or [],
        xp_history=xp_history,
    )
