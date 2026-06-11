from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

import httpx

from api.auth import get_tg_user
from db.models import SubscriptionPlan, User
from db.session import async_session_maker
from core.config import settings

router = APIRouter(prefix="/payments", tags=["payments"])

PLAN_CONFIG = {
    "basic": {
        "label": "Basic",
        "emoji": "⭐",
        "description": "160 сообщений + 40 голосовых в день",
        "months": 1,
        "days": 30,
        "stars": 50,
        "price_rub": 99,
    },
    "pro": {
        "label": "Pro",
        "emoji": "🚀",
        "description": "Безлимит · GPT-5.4-nano · Голос · Память",
        "months": 1,
        "days": 30,
        "stars": 125,
        "price_rub": 250,
    },
    "pro_year": {
        "label": "Pro — год",
        "emoji": "🚀",
        "description": "Безлимит · GPT-5.4-nano · Голос · Память · экономия 33%",
        "months": 12,
        "days": 365,
        "stars": 990,
        "price_rub": 1990,
    },
    "premium": {
        "label": "Premium",
        "emoji": "💎",
        "description": "Всё из Pro + Аналитика + Экзамены + Личный план",
        "months": 1,
        "days": 30,
        "stars": 250,
        "price_rub": 499,
    },
}

PLAN_ORDER = ["basic", "pro", "pro_year", "premium"]


async def _get_session():
    async with async_session_maker() as s:
        yield s


async def _get_user(
    tg: dict = Depends(get_tg_user),
    session: AsyncSession = Depends(_get_session),
) -> User:
    user = await session.get(User, tg["id"])
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user


# ── GET /payments/plans ────────────────────────────────────────────────────────

@router.get("/plans")
async def get_plans(user: User = Depends(_get_user)):
    until = None
    if user.subscription_until:
        until = user.subscription_until.strftime("%d.%m.%Y")

    plans = []
    for key in PLAN_ORDER:
        cfg = PLAN_CONFIG[key]
        plans.append({
            "key": key,
            "label": cfg["label"],
            "emoji": cfg["emoji"],
            "description": cfg["description"],
            "days": cfg["days"],
            "stars": cfg["stars"],
            "price_rub": cfg["price_rub"],
            "is_current": user.subscription == key or (key == "pro" and user.subscription == "pro" and cfg["days"] == 30),
        })

    return {
        "current_plan": user.subscription,
        "subscription_until": until,
        "plans": plans,
    }


# ── POST /payments/invoice ─────────────────────────────────────────────────────

class InvoiceIn(BaseModel):
    plan_key: str


@router.post("/invoice")
async def create_invoice(body: InvoiceIn, user: User = Depends(_get_user)):
    cfg = PLAN_CONFIG.get(body.plan_key)
    if not cfg:
        raise HTTPException(status_code=400, detail="Unknown plan")

    payload = f"{body.plan_key}:{cfg['days']}"

    async with httpx.AsyncClient() as client:
        resp = await client.post(
            f"https://api.telegram.org/bot{settings.BOT_TOKEN}/createInvoiceLink",
            json={
                "title": f"EngSpeech {cfg['label']}",
                "description": cfg["description"],
                "payload": payload,
                "currency": "XTR",
                "prices": [{"label": cfg["label"], "amount": cfg["stars"]}],
            },
            timeout=10,
        )

    data = resp.json()
    if not data.get("ok"):
        raise HTTPException(status_code=502, detail=data.get("description", "Telegram error"))

    return {"url": data["result"]}


# ── GET /payments/referral ─────────────────────────────────────────────────────

@router.get("/referral")
async def get_referral(
    user: User = Depends(_get_user),
    session: AsyncSession = Depends(_get_session),
):
    total = (await session.execute(
        select(func.count(User.id)).where(User.referred_by == user.id)
    )).scalar_one() or 0

    active = (await session.execute(
        select(func.count(User.id)).where(
            User.referred_by == user.id,
            User.subscription != SubscriptionPlan.FREE,
        )
    )).scalar_one() or 0

    link = f"https://t.me/{settings.BOT_USERNAME}?start=ref_{user.id}"

    return {
        "link": link,
        "total": total,
        "active": active,
        "reward_days": 7,
    }
