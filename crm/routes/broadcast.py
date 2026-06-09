import asyncio
import json
from datetime import datetime, timezone

from aiogram.exceptions import TelegramForbiddenError, TelegramAPIError
from fastapi import APIRouter, Depends, Form, Request
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from crm.templating import templates
from crm.deps import get_db, require_admin
from crm.redis_client import get_redis
from core.config import settings
from db.models import SubscriptionPlan, User

router = APIRouter()


async def _audience_stats(session: AsyncSession) -> dict:
    """Подсчёт активной и заблокированной аудитории по сегментам."""
    rows = (await session.execute(
        select(User.subscription, User.is_blocked, func.count())
        .group_by(User.subscription, User.is_blocked)
    )).all()
    stats: dict[str, dict] = {"all": {"active": 0, "blocked": 0}}
    for plan in [p.value for p in SubscriptionPlan]:
        stats[plan] = {"active": 0, "blocked": 0}
    for plan, blocked, n in rows:
        bucket = "blocked" if blocked else "active"
        if plan in stats:
            stats[plan][bucket] += n
        stats["all"][bucket] += n
    return stats


@router.get("/broadcast")
async def broadcast_page(
    request: Request,
    admin: dict = Depends(require_admin),
    session: AsyncSession = Depends(get_db),
):
    r = await get_redis()
    raw_history = await r.lrange("crm:broadcasts", 0, 19)
    history = [json.loads(h) for h in raw_history]
    audience = await _audience_stats(session)

    return templates.TemplateResponse(
        "broadcast.html",
        {
            "request": request,
            "admin": admin,
            "result": None,
            "history": history,
            "audience": audience,
            "channel_reminder_text": CHANNEL_REMINDER_TEXT,
        },
    )


CHANNEL_REMINDER_TEXT = (
    "📢 <b>Заглядывай на наш канал!</b>\n\n"
    "В <a href=\"https://t.me/engspeechtg\">@engspeechtg</a> публикуем:\n"
    "• Подборки слов, идиом и фразовых глаголов\n"
    "• Разборы типичных ошибок в английском\n"
    "• Лайфхаки и мемы про язык\n"
    "• Новости и анонсы фич EngSpeech\n\n"
    "Подпишись — там короткий полезный контент каждый день 👇"
)


@router.post("/broadcast/send")
async def broadcast_send(
    request: Request,
    text: str = Form(...),
    segment: str = Form(...),
    include_blocked: str = Form(""),  # "1" if checkbox checked
    admin: dict = Depends(require_admin),
    session: AsyncSession = Depends(get_db),
):
    query = select(User.id)
    if segment != "all":
        if segment in [p.value for p in SubscriptionPlan]:
            query = query.where(User.subscription == segment)
    if include_blocked != "1":
        query = query.where(User.is_blocked.is_(False))

    user_ids = list((await session.execute(query)).scalars().all())

    from aiogram import Bot
    bot = Bot(token=settings.BOT_TOKEN)

    sent_count = 0
    failed_count = 0
    blocked_now = 0  # юзеры, помеченные как заблокировавшие бота в эту рассылку

    now = datetime.now(timezone.utc)
    for uid in user_ids:
        try:
            await bot.send_message(uid, text, parse_mode="HTML")
            sent_count += 1
        except TelegramForbiddenError:
            # User has blocked the bot — отметим в БД и не будем туда больше слать
            blocked_now += 1
            failed_count += 1
            user = await session.get(User, uid)
            if user and not user.is_blocked:
                user.is_blocked = True
                user.blocked_at = now
            await session.commit()
        except TelegramAPIError:
            failed_count += 1
        except Exception:
            failed_count += 1
        await asyncio.sleep(0.05)  # respect Telegram rate limits

    await bot.session.close()

    r = await get_redis()
    entry = json.dumps({
        "text": text[:100],
        "segment": segment,
        "sent": sent_count,
        "failed": failed_count,
        "blocked": blocked_now,
        "ts": now.isoformat(),
    })
    await r.lpush("crm:broadcasts", entry)
    await r.ltrim("crm:broadcasts", 0, 19)

    raw_history = await r.lrange("crm:broadcasts", 0, 19)
    history = [json.loads(h) for h in raw_history]
    audience = await _audience_stats(session)

    return templates.TemplateResponse(
        "broadcast.html",
        {
            "request": request,
            "admin": admin,
            "result": {
                "sent": sent_count,
                "failed": failed_count,
                "blocked": blocked_now,
                "total": len(user_ids),
                "segment": segment,
                "include_blocked": include_blocked == "1",
            },
            "history": history,
            "audience": audience,
            "channel_reminder_text": CHANNEL_REMINDER_TEXT,
        },
    )
