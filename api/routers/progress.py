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


LEVEL_XP = {"A1": 0, "A2": 300, "B1": 1000, "B2": 2500, "C1": 5000, "C2": 9000}
LEVELS_ORDER = ["A1", "A2", "B1", "B2", "C1", "C2"]


class ProgressOut(BaseModel):
    first_name: str
    level: str
    xp: int
    xp_in_level: int
    xp_to_next: int
    next_level: str | None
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
    native_lang: str


SUPPORTED_LANGS = {"ru", "uk", "be", "kk", "ro", "uz"}

class SettingsPatch(BaseModel):
    checkin_topic: str | None = None
    notifications_enabled: bool | None = None
    native_lang: str | None = None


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

    lvl = user.level if user.level in LEVELS_ORDER else "A1"
    lvl_idx = LEVELS_ORDER.index(lvl)
    current_floor = LEVEL_XP[lvl]
    if lvl_idx + 1 < len(LEVELS_ORDER):
        next_lvl = LEVELS_ORDER[lvl_idx + 1]
        next_floor = LEVEL_XP[next_lvl]
        xp_in_level = user.xp - current_floor
        xp_to_next = next_floor - current_floor
    else:
        next_lvl = None
        xp_in_level = user.xp - current_floor
        xp_to_next = xp_in_level or 1

    return ProgressOut(
        first_name=user.first_name,
        level=user.level,
        xp=user.xp,
        xp_in_level=max(0, xp_in_level),
        xp_to_next=xp_to_next,
        next_level=next_lvl,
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
        native_lang=user.native_lang or "ru",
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
    if body.native_lang is not None and body.native_lang in SUPPORTED_LANGS:
        user.native_lang = body.native_lang
    await session.commit()
    return {"ok": True}


@router.get("/weekly-plan")
async def get_weekly_plan(
    user: User = Depends(_get_user),
    session: AsyncSession = Depends(_get_session),
):
    from datetime import date
    from services.ai_service import generate_weekly_plan
    from db.models import Word
    from sqlalchemy import select as sa_select, func as sa_func

    log = dict(user.activity_log or {})
    iso_week = date.today().isocalendar()[:2]  # (year, week)
    cached = log.get("weekly_plan", {})

    if cached.get("week") == list(iso_week) and cached.get("text"):
        return {"text": cached["text"], "fresh": False}

    # Generate new plan
    due_count = (await session.execute(
        sa_select(sa_func.count()).select_from(Word)
        .where(Word.user_id == user.id, Word.next_review <= date.today())
    )).scalar() or 0

    text = await generate_weekly_plan(
        level=user.level or "B1",
        weak_topics=list(user.weak_topics or []),
        due_count=due_count,
        streak=user.streak or 0,
        native_lang=user.native_lang or "ru",
    )

    log["weekly_plan"] = {"week": list(iso_week), "text": text}
    user.activity_log = log
    await session.commit()
    return {"text": text, "fresh": True}
