"""
Бот поддержки EngSpeech.
- Пользователь выбирает категорию: техподдержка / сотрудничество / реклама / отзыв.
- Сообщение пересылается администратору с меткой категории.
- Ответ администратора (reply на переадресованное сообщение) идёт обратно.
- За отзыв — автоматически +1 день Pro (максимум раз в 7 дней).
- Маппинг и состояния хранятся в Redis (не файл).
"""

import asyncio
import logging
import os
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone

import redis.asyncio as aioredis
from aiogram import Bot, Dispatcher, F
from aiogram.client.default import DefaultBotProperties
from aiogram.filters import CommandStart
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)

SUPPORT_BOT_TOKEN = os.getenv("SUPPORT_BOT_TOKEN", "")
MAIN_BOT_TOKEN = os.getenv("BOT_TOKEN", "")
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379")
DATABASE_URL = os.getenv("DATABASE_URL", "")
ADMIN_ID = 2004663709

REVIEW_REWARD_DAYS = 1
REVIEW_COOLDOWN_DAYS = 7

# Redis TTLs
STATE_TTL = 3600          # 1 час — состояние выбора категории
MAPPING_TTL = 7 * 86400   # 7 дней — маппинг forwarded_msg_id → user_id
REWARD_TTL = 7 * 86400    # 7 дней — кулдаун награды за отзыв

dp = Dispatcher()
_redis: aioredis.Redis | None = None


def _r() -> aioredis.Redis:
    return _redis


# ── БД ────────────────────────────────────────────────────────────────────────

_engine = None
_AsyncSession = None


def _get_db_session():
    global _engine, _AsyncSession
    if _engine is None and DATABASE_URL:
        from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
        from sqlalchemy.orm import sessionmaker
        _engine = create_async_engine(DATABASE_URL, pool_pre_ping=True)
        _AsyncSession = sessionmaker(_engine, class_=AsyncSession, expire_on_commit=False)
    return _AsyncSession


async def _grant_review_reward(user_id: int) -> bool:
    """Даёт +1 день Pro. Возвращает True если выдано."""
    SessionLocal = _get_db_session()
    if SessionLocal is None:
        return False

    from db.models import SubscriptionPlan, User

    try:
        async with SessionLocal() as session:
            user = await session.get(User, user_id)
            if user is None:
                return False

            now = datetime.now(timezone.utc)
            current = user.subscription_until
            if current and current.tzinfo is None:
                current = current.replace(tzinfo=timezone.utc)

            if user.subscription == SubscriptionPlan.FREE:
                user.subscription = SubscriptionPlan.PRO
                user.subscription_until = now + timedelta(days=REVIEW_REWARD_DAYS)
            else:
                base = max(current, now) if current else now
                user.subscription_until = base + timedelta(days=REVIEW_REWARD_DAYS)
                # Upgrade Basic → Pro
                if user.subscription == SubscriptionPlan.BASIC:
                    user.subscription = SubscriptionPlan.PRO

            await session.commit()
        return True
    except Exception as e:
        logging.error("Review reward DB error: %s", e)
        return False


# ── Клавиатуры ────────────────────────────────────────────────────────────────

def _category_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔧 Техническая поддержка", callback_data="cat:tech")],
        [InlineKeyboardButton(text="🤝 Сотрудничество", callback_data="cat:collab")],
        [InlineKeyboardButton(text="📢 Реклама", callback_data="cat:ads")],
        [InlineKeyboardButton(text="⭐ Оставить отзыв", callback_data="cat:review")],
    ])


def _back_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="← Назад", callback_data="cat:back")],
    ])


# ── Категории ─────────────────────────────────────────────────────────────────

CATEGORIES = {
    "tech":   ("🔧", "Техническая поддержка"),
    "collab": ("🤝", "Сотрудничество"),
    "ads":    ("📢", "Реклама"),
    "review": ("⭐", "Отзыв"),
}

CATEGORY_PROMPTS = {
    "tech":   "🔧 <b>Техническая поддержка</b>\n\nОпиши проблему — что происходит, в каком разделе, если есть скриншот — прикрепи.",
    "collab": "🤝 <b>Сотрудничество</b>\n\nРасскажи о предложении — мы внимательно читаем каждое.",
    "ads":    "📢 <b>Реклама</b>\n\nОпиши формат, аудиторию и бюджет — ответим в ближайшее время.",
}

REVIEW_PROMPT_WITH_REWARD = (
    "⭐ <b>Оставить отзыв</b>\n\n"
    "Напиши честный отзыв о боте — что нравится, что можно улучшить.\n\n"
    "За отзыв ты получишь <b>+1 день Pro</b> 🎁\n"
    "<i>(не чаще одного раза в 7 дней)</i>"
)

REVIEW_PROMPT_NO_REWARD = (
    "⭐ <b>Оставить отзыв</b>\n\n"
    "Напиши честный отзыв о боте — что нравится, что можно улучшить.\n"
    "Мы внимательно читаем каждый отзыв."
)


# ── Старт ─────────────────────────────────────────────────────────────────────

@dp.message(CommandStart())
async def cmd_start(message: Message) -> None:
    await _r().delete(f"support:state:{message.from_user.id}")
    await message.answer(
        "👋 <b>Добро пожаловать в поддержку EngSpeech!</b>\n\n"
        "Выбери тему обращения:",
        reply_markup=_category_kb(),
    )


# ── Выбор категории ───────────────────────────────────────────────────────────

@dp.callback_query(F.data.startswith("cat:"))
async def choose_category(call: CallbackQuery) -> None:
    cat = call.data.split(":")[1]

    if cat == "back":
        await _r().delete(f"support:state:{call.from_user.id}")
        await call.message.edit_text(
            "Выбери тему обращения:",
            reply_markup=_category_kb(),
        )
        return

    if cat not in CATEGORIES:
        await call.answer()
        return

    await _r().setex(f"support:state:{call.from_user.id}", STATE_TTL, cat)

    if cat == "review":
        promo_enabled = (await _r().get(b"admin:review_notify_enabled")) != b"0"
        prompt = REVIEW_PROMPT_WITH_REWARD if promo_enabled else REVIEW_PROMPT_NO_REWARD
    else:
        prompt = CATEGORY_PROMPTS[cat]

    await call.message.edit_text(
        prompt + "\n\n<i>Напиши своё сообщение ↓</i>",
        reply_markup=_back_kb(),
    )


# ── Ответ администратора ──────────────────────────────────────────────────────

@dp.message(F.chat.id == ADMIN_ID, F.reply_to_message)
async def admin_reply(message: Message, bot: Bot) -> None:
    key = f"support:map:{message.reply_to_message.message_id}"
    user_id_raw = await _r().get(key)

    if user_id_raw is None:
        await message.answer("⚠️ Не удалось определить получателя (маппинг не найден).")
        return

    user_id = int(user_id_raw)
    try:
        await bot.send_message(
            user_id,
            f"💬 <b>Ответ поддержки:</b>\n\n{message.text or message.caption or ''}",
        )
    except Exception:
        await message.answer("⚠️ Не удалось доставить ответ пользователю.")
        return

    try:
        await message.react([{"type": "emoji", "emoji": "✅"}])
    except Exception:
        pass


# ── Сообщение от пользователя ─────────────────────────────────────────────────

@dp.message(F.chat.type == "private")
async def user_message(message: Message, bot: Bot) -> None:
    user = message.from_user

    cat_raw = await _r().get(f"support:state:{user.id}")
    cat = cat_raw.decode() if cat_raw else "tech"
    emoji, cat_label = CATEGORIES.get(cat, ("🔧", "Техническая поддержка"))

    name = user.full_name
    username = f" (@{user.username})" if user.username else ""
    header = (
        f"{emoji} <b>[{cat_label.upper()}]</b>\n"
        f"👤 <b>{name}</b>{username}  ·  🆔 <code>{user.id}</code>\n\n"
    )

    try:
        if message.text:
            sent = await bot.send_message(ADMIN_ID, header + message.text)
        elif message.photo:
            sent = await bot.send_photo(
                ADMIN_ID, message.photo[-1].file_id,
                caption=header + (message.caption or ""),
            )
        elif message.voice:
            sent = await bot.send_voice(ADMIN_ID, message.voice.file_id, caption=header)
        elif message.video:
            sent = await bot.send_video(
                ADMIN_ID, message.video.file_id,
                caption=header + (message.caption or ""),
            )
        elif message.document:
            sent = await bot.send_document(
                ADMIN_ID, message.document.file_id,
                caption=header + (message.caption or ""),
            )
        else:
            await message.answer("⚠️ Этот тип сообщений не поддерживается.")
            return

        await _r().setex(f"support:map:{sent.message_id}", MAPPING_TTL, str(user.id))
        await _r().delete(f"support:state:{user.id}")

        # Для отзывов — проверяем кулдаун и выдаём награду
        if cat == "review":
            reward_key = f"support:review_reward:{user.id}"
            already_rewarded = await _r().exists(reward_key)
            promo_enabled = (await _r().get(b"admin:review_notify_enabled")) != b"0"

            if already_rewarded:
                ttl = await _r().ttl(reward_key)
                days_left = max(1, ttl // 86400)
                await message.answer(
                    "✅ <b>Отзыв получен, спасибо!</b>\n\n"
                    f"<i>Награда за отзыв уже была получена. "
                    f"Следующая доступна через {days_left} дн.</i>\n\n"
                    "Если нужно написать ещё — выбери тему:",
                    reply_markup=_category_kb(),
                )
            elif not promo_enabled:
                await message.answer(
                    "✅ <b>Отзыв получен, спасибо!</b>\n\n"
                    "<i>Акция временно приостановлена — следи за обновлениями.</i>\n\n"
                    "Если нужно написать ещё — выбери тему:",
                    reply_markup=_category_kb(),
                )
            else:
                granted = await _grant_review_reward(user.id)
                if granted:
                    await _r().setex(reward_key, REWARD_TTL, "1")
                    await message.answer(
                        "✅ <b>Отзыв получен, спасибо!</b>\n\n"
                        "🎁 Тебе начислен <b>+1 день Pro</b> в знак благодарности.\n"
                        "Открой @EngSpeechBot и наслаждайся безлимитом!\n\n"
                        "Если нужно написать ещё — выбери тему:",
                        reply_markup=_category_kb(),
                    )
                    # Уведомление из основного бота
                    if MAIN_BOT_TOKEN:
                        try:
                            main_bot = Bot(
                                token=MAIN_BOT_TOKEN,
                                default=DefaultBotProperties(parse_mode="HTML"),
                            )
                            await main_bot.send_message(
                                user.id,
                                "🎁 <b>+1 день Pro начислен!</b>\n\n"
                                "Спасибо за отзыв в @EngSpeech_support_bot — "
                                "твоя подписка Pro продлена на <b>1 день</b>.\n\n"
                                "<i>Следующая награда доступна через 7 дней.</i>",
                            )
                            await main_bot.session.close()
                        except Exception as e:
                            logging.warning("Main bot notify error: %s", e)
                else:
                    await message.answer(
                        "✅ <b>Отзыв получен, спасибо!</b>\n\n"
                        "<i>Не удалось начислить бонус автоматически — "
                        "наша команда сделает это вручную.</i>\n\n"
                        "Если нужно написать ещё — выбери тему:",
                        reply_markup=_category_kb(),
                    )
        else:
            await message.answer(
                "✅ Сообщение получено! Ответим в ближайшее время.\n\n"
                "Если нужно написать ещё — выбери тему:",
                reply_markup=_category_kb(),
            )
    except Exception as e:
        logging.error("Failed to forward message: %s", e)
        await message.answer("⚠️ Не удалось отправить сообщение. Попробуй позже.")


# ── Запуск ────────────────────────────────────────────────────────────────────

async def main() -> None:
    global _redis
    logging.basicConfig(level=logging.INFO)
    _redis = aioredis.from_url(REDIS_URL, decode_responses=False)
    bot = Bot(token=SUPPORT_BOT_TOKEN, default=DefaultBotProperties(parse_mode="HTML"))
    try:
        await dp.start_polling(bot)
    finally:
        await _redis.aclose()
        if _engine:
            await _engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
