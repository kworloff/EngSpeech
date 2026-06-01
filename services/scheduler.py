import asyncio
from datetime import datetime, timedelta, timezone

from aiogram import Bot
from loguru import logger
from sqlalchemy import func, select

from db.models import User, Word
from db.session import async_session_maker

# Moscow = UTC+3
_MSK_OFFSET = 3


async def _sleep_until(hour: int) -> None:
    """Sleep until the next occurrence of hour:00 Moscow time."""
    now = datetime.now(timezone.utc)
    utc_hour = (hour - _MSK_OFFSET) % 24
    target = now.replace(hour=utc_hour, minute=0, second=0, microsecond=0)
    if target <= now:
        target += timedelta(days=1)
    await asyncio.sleep((target - now).total_seconds())


async def _send_safe(bot: Bot, user_id: int, text: str) -> None:
    try:
        await bot.send_message(user_id, text)
    except Exception:
        pass


# ── Due cards reminder — 10:00 MSK ────────────────────────────────────────────

async def due_cards_loop(bot: Bot) -> None:
    while True:
        await _sleep_until(hour=10)
        try:
            async with async_session_maker() as session:
                rows = (await session.execute(
                    select(Word.user_id, func.count(Word.id).label("cnt"))
                    .where(Word.next_review <= datetime.now(timezone.utc))
                    .group_by(Word.user_id)
                )).all()

            for user_id, cnt in rows:
                n = f"{cnt} {'слово' if cnt == 1 else 'слова' if 2 <= cnt <= 4 else 'слов'}"
                await _send_safe(
                    bot, user_id,
                    f"🃏 <b>Время повторить слова!</b>\n\n"
                    f"У тебя <b>{n}</b> готово к повторению.\n"
                    f"Зайди в 📚 Словарь → Повторять сейчас.",
                )
                await asyncio.sleep(0.05)
        except Exception as e:
            logger.warning(f"due_cards_loop error: {e}")


# ── Streak reminder — 20:00 MSK ───────────────────────────────────────────────

async def streak_reminder_loop(bot: Bot) -> None:
    while True:
        await _sleep_until(hour=20)
        try:
            today_utc = datetime.now(timezone.utc).date()
            async with async_session_maker() as session:
                users = (await session.execute(
                    select(User.id, User.streak)
                    .where(
                        User.streak > 0,
                        func.date(User.last_active) < today_utc,
                    )
                )).all()

            for user_id, streak in users:
                days = f"{streak} {'день' if streak == 1 else 'дня' if 2 <= streak <= 4 else 'дней'}"
                await _send_safe(
                    bot, user_id,
                    f"🔥 <b>Не потеряй стрик!</b>\n\n"
                    f"Ты занимаешься уже <b>{days}</b> подряд — не прерывай серию.\n"
                    f"Напиши пару фраз в 💬 Чат или повтори слова — этого достаточно.",
                )
                await asyncio.sleep(0.05)
        except Exception as e:
            logger.warning(f"streak_reminder_loop error: {e}")


# ── Subscription expiry — 12:00 MSK ──────────────────────────────────────────

async def subscription_expiry_loop(bot: Bot) -> None:
    while True:
        await _sleep_until(hour=12)
        try:
            now = datetime.now(timezone.utc)
            window_start = now + timedelta(days=2, hours=23)
            window_end = now + timedelta(days=3, hours=1)
            async with async_session_maker() as session:
                users = (await session.execute(
                    select(User.id, User.subscription, User.subscription_until)
                    .where(
                        User.subscription != "free",
                        User.subscription_until >= window_start,
                        User.subscription_until <= window_end,
                    )
                )).all()

            plan_names = {"basic": "Basic", "pro": "Pro", "premium": "Premium"}
            for user_id, plan, until in users:
                name = plan_names.get(plan, plan)
                await _send_safe(
                    bot, user_id,
                    f"⏰ <b>Подписка {name} заканчивается через 3 дня</b>\n\n"
                    f"Срок: {until.strftime('%d.%m.%Y')}\n\n"
                    f"Продли в разделе 💎 Тарифы чтобы не потерять безлимитный доступ.",
                )
                await asyncio.sleep(0.05)
        except Exception as e:
            logger.warning(f"subscription_expiry_loop error: {e}")
