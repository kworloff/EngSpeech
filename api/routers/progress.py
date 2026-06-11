from datetime import date, timedelta, timezone
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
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
        raise HTTPException(status_code=404, detail="User not found")
    return user


class XpDay(BaseModel):
    date: str
    xp: int


class ProgressOut(BaseModel):
    first_name: str
    level: str
    xp: int
    streak: int
    checkin_streak: int
    subscription: str
    word_count: int
    due_count: int
    weak_topics: list[str]
    xp_history: list[XpDay]


class SettingsOut(BaseModel):
    first_name: str
    level: str
    subscription: str
    checkin_topic: str | None
    notifications_enabled: bool
    created_at: str


class SettingsPatch(BaseModel):
    checkin_topic: str | None = None
    notifications_enabled: bool | None = None


@router.get("", response_model=ProgressOut)
async def get_progress(user: User = Depends(_get_user), session: AsyncSession = Depends(_get_session)):
    from db.models import Word

    now = datetime.now(timezone.utc)

    word_count = (await session.execute(
        select(func.count()).select_from(Word).where(Word.user_id == user.id)
    )).scalar() or 0

    due_count = (await session.execute(
        select(func.count()).select_from(Word)
        .where(Word.user_id == user.id)
        .where((Word.next_review == None) | (Word.next_review <= now))
    )).scalar() or 0

    xp_history: list[XpDay] = []
    activity = user.activity_log or {}
    today = date.today()
    for i in range(13, -1, -1):
        day = today - timedelta(days=i)
        key = f"xp_{day.isoformat()}"
        xp_history.append(XpDay(date=day.isoformat(), xp=activity.get(key, 0)))

    return ProgressOut(
        first_name=user.first_name,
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


@router.get("/settings", response_model=SettingsOut)
async def get_settings(user: User = Depends(_get_user)):
    mem = user.memory or {}
    return SettingsOut(
        first_name=user.first_name,
        level=user.level,
        subscription=user.subscription,
        checkin_topic=user.checkin_topic,
        notifications_enabled=bool(mem.get("notify_enabled", True)),
        created_at=user.created_at.strftime("%d.%m.%Y") if user.created_at else "—",
    )


@router.patch("/settings")
async def patch_settings(
    body: SettingsPatch,
    user: User = Depends(_get_user),
    session: AsyncSession = Depends(_get_session),
):
    if body.checkin_topic is not None:
        user.checkin_topic = body.checkin_topic.strip()[:256] or None
    if body.notifications_enabled is not None:
        mem = dict(user.memory or {})
        mem["notify_enabled"] = body.notifications_enabled
        user.memory = mem
    await session.commit()
    return {"ok": True}
