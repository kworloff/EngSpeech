import asyncio
from datetime import date, datetime, timedelta, timezone

from aiogram import Bot
from loguru import logger
from sqlalchemy import func, select

from db.models import Promocode, SubscriptionPlan, User, Word
from db.session import async_session_maker
from services.context_store import _r as _main_redis

REVIEW_NOTIFY_KEY = "admin:review_notify_enabled"
_WINBACK_PROMO = "COMEBACK30"


async def _ensure_winback_promo() -> None:
    """Create COMEBACK30 promo if it doesn't exist or has expired."""
    async with async_session_maker() as session:
        promo = (await session.execute(
            select(Promocode).where(Promocode.code == _WINBACK_PROMO)
        )).scalar_one_or_none()
        now = datetime.now(timezone.utc)
        if promo:
            expires = promo.expires_at if promo.expires_at.tzinfo else promo.expires_at.replace(tzinfo=timezone.utc)
            if now < expires and promo.is_active:
                return
            promo.is_active = False
            await session.commit()
        # Create fresh promo valid for 90 days, 10k activations
        session.add(Promocode(
            code=_WINBACK_PROMO,
            plan="basic",
            days=7,
            max_activations=10000,
            expires_at=now + timedelta(days=90),
            created_by=988329138,  # admin id
        ))
        await session.commit()

# Moscow = UTC+3
_MSK_OFFSET = 3


def notify_enabled(user_memory: dict | None) -> bool:
    if user_memory is None:
        return True
    return user_memory.get("notify_enabled", True)


async def _sleep_until(hour: int, weekday: int | None = None) -> None:
    """Sleep until the next occurrence of hour:00 Moscow time.
    If weekday is given (0=Mon…6=Sun), sleep until that weekday at that hour."""
    now = datetime.now(timezone.utc)
    utc_hour = (hour - _MSK_OFFSET) % 24
    target = now.replace(hour=utc_hour, minute=0, second=0, microsecond=0)
    if target <= now:
        target += timedelta(days=1)
    if weekday is not None:
        while target.weekday() != weekday:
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
                user_ids = [r[0] for r in rows]
                cnt_map = {r[0]: r[1] for r in rows}
                if user_ids:
                    memories = (await session.execute(
                        select(User.id, User.memory).where(User.id.in_(user_ids))
                    )).all()
                    mem_map = {r[0]: r[1] for r in memories}
                else:
                    mem_map = {}

            for user_id, cnt in cnt_map.items():
                if not notify_enabled(mem_map.get(user_id)):
                    continue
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
                    select(User.id, User.streak, User.memory)
                    .where(
                        User.streak > 0,
                        func.date(User.last_active) < today_utc,
                    )
                )).all()

            for user_id, streak, memory in users:
                if not notify_enabled(memory):
                    continue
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
                    select(User.id, User.subscription, User.subscription_until, User.memory)
                    .where(
                        User.subscription != "free",
                        User.subscription_until >= window_start,
                        User.subscription_until <= window_end,
                    )
                )).all()

            plan_names = {"basic": "Basic", "pro": "Pro", "premium": "Premium"}
            for user_id, plan, until, memory in users:
                if not notify_enabled(memory):
                    continue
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


# ── Weekly report — Sunday 10:00 MSK ─────────────────────────────────────────

def _week_summary(activity_log: dict) -> tuple[int, int]:
    """Returns (messages_this_week, active_days_this_week)."""
    today = date.today()
    msgs = 0
    active_days = 0
    for i in range(7):
        d = (today - timedelta(days=i)).isoformat()
        count = activity_log.get(d, 0)
        msgs += count
        if count > 0:
            active_days += 1
    return msgs, active_days


async def weekly_report_loop(bot: Bot) -> None:
    while True:
        await _sleep_until(hour=10, weekday=6)  # Sunday
        try:
            async with async_session_maker() as session:
                users = (await session.execute(
                    select(User.id, User.xp, User.streak, User.level,
                           User.activity_log, User.weak_topics, User.memory)
                    .where(User.last_active.isnot(None))
                )).all()

            for user_id, xp, streak, level, activity_log, weak_topics, memory in users:
                if not notify_enabled(memory):
                    continue
                log = activity_log or {}
                msgs, active_days = _week_summary(log)
                if msgs == 0:
                    continue  # не было активности — не беспокоим

                streak_line = f"🔥 Стрик: <b>{streak} дн.</b>\n" if streak > 1 else ""
                weak_line = ""
                if weak_topics:
                    top = ", ".join(weak_topics[:3])
                    weak_line = f"📌 Работаем над: <i>{top}</i>\n"

                days_word = (
                    "день" if active_days == 1
                    else "дня" if 2 <= active_days <= 4
                    else "дней"
                )
                msgs_word = (
                    "сообщение" if msgs == 1
                    else "сообщения" if 2 <= msgs <= 4
                    else "сообщений"
                )

                await _send_safe(
                    bot, user_id,
                    f"📊 <b>Итоги недели</b>\n\n"
                    f"💬 Написано: <b>{msgs} {msgs_word}</b>\n"
                    f"📅 Активных дней: <b>{active_days} {days_word}</b>\n"
                    f"{streak_line}"
                    f"🎓 Уровень: <b>{level}</b>   ·   XP: <b>{xp}</b>\n"
                    f"{weak_line}\n"
                    f"Продолжай в том же духе — до следующей недели! 💪",
                )
                await asyncio.sleep(0.05)
        except Exception as e:
            logger.warning(f"weekly_report_loop error: {e}")


# ── Daily Check-in reminder — 9:00 MSK ───────────────────────────────────────

async def checkin_reminder_loop(bot: Bot) -> None:
    while True:
        await _sleep_until(hour=9)
        try:
            today = date.today()
            paid_plans = [SubscriptionPlan.BASIC, SubscriptionPlan.PRO, SubscriptionPlan.PREMIUM]
            async with async_session_maker() as session:
                users = (await session.execute(
                    select(User.id, User.checkin_topic, User.checkin_last_date,
                           User.checkin_streak, User.memory)
                    .where(
                        User.checkin_topic.isnot(None),
                        User.subscription.in_([p.value for p in paid_plans]),
                    )
                )).all()

            for user_id, topic, last_date, streak, memory in users:
                if not notify_enabled(memory):
                    continue
                if last_date == today:
                    continue  # already done today
                streak_line = ""
                if streak > 0:
                    days = f"{streak} {'день' if streak == 1 else 'дня' if 2 <= streak <= 4 else 'дней'}"
                    streak_line = f"\n🔥 Стрик: {days}"
                await _send_safe(
                    bot, user_id,
                    f"🌅 <b>Время для Daily Check-in!</b>\n\n"
                    f"Тема: <b>{topic}</b>{streak_line}\n\n"
                    f"Зайди в 👤 Профиль → 🌅 Daily Check-in и ответь на 3 вопроса.",
                )
                await asyncio.sleep(0.05)
        except Exception as e:
            logger.warning(f"checkin_reminder_loop error: {e}")


# ── Free-user upsell reminder — daily 13:00 MSK, per-user cooldown 3 days ────

async def free_upsell_loop(bot: Bot) -> None:
    while True:
        await _sleep_until(hour=13)
        try:
            async with async_session_maker() as session:
                users = (await session.execute(
                    select(User.id, User.memory)
                    .where(User.subscription == SubscriptionPlan.FREE)
                    .where(User.last_active.isnot(None))
                )).all()

            r = _main_redis()
            for user_id, memory in users:
                if not notify_enabled(memory):
                    continue
                key = f"upsell:free_notify:{user_id}"
                if await r.exists(key):
                    continue
                await _send_safe(
                    bot, user_id,
                    "💎 <b>Открой полный EngSpeech</b>\n\n"
                    "На бесплатном плане доступно только 5 сообщений в день.\n\n"
                    "⚡ <b>Pro</b> — безлимит · GPT-5.4-nano · голосовые · "
                    "оценка произношения · Shadowing Mode\n\n"
                    "От <b>250 ₽/мес</b> — попробуй сегодня 👇\n\n"
                    "/start → 💎 Тарифы",
                )
                await r.setex(key, 3 * 86400, "1")  # кулдаун 3 дня
                await asyncio.sleep(0.05)
        except Exception as e:
            logger.warning(f"free_upsell_loop error: {e}")


# ── Weekly review reward reminder — Monday 12:00 MSK ─────────────────────────

async def review_notify_loop(bot: Bot) -> None:
    while True:
        await _sleep_until(hour=12, weekday=0)  # Monday
        try:
            val = await _main_redis().get(REVIEW_NOTIFY_KEY)
            if val == "0":
                continue  # отключено в админ-панели

            async with async_session_maker() as session:
                users = (await session.execute(
                    select(User.id, User.memory)
                    .where(User.last_active.isnot(None))
                )).all()

            from services.context_store import _r as redis
            r = redis()

            for user_id, memory in users:
                if not notify_enabled(memory):
                    continue
                # Не отправляем тем, кто получил награду в последние 7 дней
                already = await r.exists(f"support:review_reward:{user_id}")
                if already:
                    continue
                await _send_safe(
                    bot, user_id,
                    "⭐ <b>Оставь отзыв — получи +1 день Pro!</b>\n\n"
                    "Твоё мнение очень важно для нас.\n\n"
                    "Напиши в @EngSpeech_support_bot честный отзыв о боте "
                    "и мы сразу добавим тебе <b>1 бесплатный день Pro</b>.\n\n"
                    "<i>Не чаще одного раза в 7 дней.</i>",
                )
                await asyncio.sleep(0.05)
        except Exception as e:
            logger.warning(f"review_notify_loop error: {e}")


# ── Win-back: re-engage users whose subscription expired 7 days ago ────────────

async def win_back_loop(bot: Bot) -> None:
    await _ensure_winback_promo()
    while True:
        await _sleep_until(hour=14)  # 14:00 MSK
        try:
            now = datetime.now(timezone.utc)
            # Target: subscription expired 6–8 days ago (window to avoid re-sending daily)
            expired_from = now - timedelta(days=8)
            expired_to = now - timedelta(days=6)

            async with async_session_maker() as session:
                rows = (await session.execute(
                    select(User.id, User.memory, User.activity_log)
                    .where(
                        User.subscription == SubscriptionPlan.FREE,
                        User.subscription_until.isnot(None),
                        User.subscription_until >= expired_from,
                        User.subscription_until <= expired_to,
                        User.last_active.isnot(None),
                    )
                )).all()

            for user_id, memory, activity_log in rows:
                if not notify_enabled(memory):
                    continue
                log = activity_log or {}
                if log.get("winback_sent"):
                    continue

                await _send_safe(
                    bot, user_id,
                    "🔔 <b>Соскучились по тебе в EngSpeech!</b>\n\n"
                    "Твоя подписка истекла — но мы хотим помочь продолжить путь к свободному English.\n\n"
                    "🎁 <b>Возвращайся со скидкой 30%:</b> используй промокод\n\n"
                    "<code>COMEBACK30</code>\n\n"
                    "Активируй командой /promo COMEBACK30\n"
                    "Даёт 7 дней Pro бесплатно 🚀",
                )
                # Mark as sent to avoid repeat
                async with async_session_maker() as upd_session:
                    user_obj = await upd_session.get(User, user_id)
                    if user_obj:
                        log2 = dict(user_obj.activity_log or {})
                        log2["winback_sent"] = True
                        user_obj.activity_log = log2
                        await upd_session.commit()

                await asyncio.sleep(0.05)
        except Exception as e:
            logger.warning(f"win_back_loop error: {e}")


# ── Hot lead: streak 3+ days + hit free limit → personal promo ────────────────

async def hot_lead_loop(bot: Bot) -> None:
    """Every 2 hours: free users with streak≥3 who hit their daily limit → send 7-day Pro promo."""
    await asyncio.sleep(600)  # initial delay — bot startup
    while True:
        try:
            async with async_session_maker() as session:
                # Free users, streak 3+, hit the daily limit (5 msgs)
                candidates = (await session.execute(
                    select(User)
                    .where(
                        User.subscription == SubscriptionPlan.FREE,
                        User.streak >= 3,
                        User.messages_today >= 5,
                    )
                )).scalars().all()

                for user in candidates:
                    log = dict(user.activity_log or {})
                    if log.get("hot_lead_sent"):
                        continue

                    code = f"HOT{user.id}"

                    # Ensure promo exists (idempotent)
                    existing = (await session.execute(
                        select(Promocode).where(Promocode.code == code)
                    )).scalar_one_or_none()

                    if not existing:
                        from services.promo_service import create_promo
                        try:
                            await create_promo(
                                session=session,
                                code=code,
                                plan=SubscriptionPlan.PRO,
                                days=7,
                                max_activations=1,
                                valid_days=4,
                            )
                        except Exception:
                            continue

                    await _send_safe(
                        bot, user.id,
                        f"🔥 Стрик {user.streak} {'день' if user.streak < 5 else 'дней'} — ты в ударе!\n\n"
                        f"Видим что лимита не хватает — специально для тебя:\n"
                        f"<b>7 дней Pro бесплатно</b>\n\n"
                        f"Активируй: /promo {code}\n"
                        f"(действует 4 дня)",
                    )

                    log["hot_lead_sent"] = date.today().isoformat()
                    user.activity_log = log
                    await session.commit()
                    await asyncio.sleep(0.1)

        except Exception as e:
            logger.warning(f"hot_lead_loop error: {e}")

        await asyncio.sleep(7200)  # every 2 hours
