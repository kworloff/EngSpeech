import asyncio

from fastapi import APIRouter, Depends, Form, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from crm.templating import templates
from crm.deps import get_db, require_admin
from core.config import settings
from db.models import SubscriptionPlan, User

router = APIRouter()


@router.get("/broadcast")
async def broadcast_page(
    request: Request,
    admin: dict = Depends(require_admin),
):
    return templates.TemplateResponse(
        "broadcast.html",
        {
            "request": request,
            "admin": admin,
            "result": None,
        },
    )


@router.post("/broadcast/send")
async def broadcast_send(
    request: Request,
    text: str = Form(...),
    segment: str = Form(...),
    admin: dict = Depends(require_admin),
    session: AsyncSession = Depends(get_db),
):
    query = select(User.id)
    if segment != "all":
        if segment in [p.value for p in SubscriptionPlan]:
            query = query.where(User.subscription == segment)

    user_ids = list((await session.execute(query)).scalars().all())

    from aiogram import Bot
    bot = Bot(token=settings.BOT_TOKEN)

    sent_count = 0
    failed_count = 0

    for uid in user_ids:
        try:
            await bot.send_message(uid, text, parse_mode="HTML")
            sent_count += 1
        except Exception:
            failed_count += 1
        await asyncio.sleep(0.05)  # respect Telegram rate limits

    await bot.session.close()

    return templates.TemplateResponse(
        "broadcast.html",
        {
            "request": request,
            "admin": admin,
            "result": {
                "sent": sent_count,
                "failed": failed_count,
                "total": len(user_ids),
                "segment": segment,
            },
        },
    )
