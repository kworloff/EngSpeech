"""
Бот поддержки EngSpeech.
- Пользователь выбирает категорию: техподдержка / сотрудничество / реклама.
- Сообщение пересылается администратору с меткой категории.
- Ответ администратора (reply на переадресованное сообщение) идёт обратно.
- Маппинг и состояния хранятся в Redis (не файл).
"""

import asyncio
import logging
import os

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
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379")
ADMIN_ID = 2004663709

# Redis TTLs
STATE_TTL = 3600        # 1 час — состояние выбора категории
MAPPING_TTL = 7 * 86400  # 7 дней — маппинг forwarded_msg_id → user_id

dp = Dispatcher()
_redis: aioredis.Redis | None = None


def _r() -> aioredis.Redis:
    return _redis


# ── Клавиатуры ────────────────────────────────────────────────────────────────

def _category_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔧 Техническая поддержка", callback_data="cat:tech")],
        [InlineKeyboardButton(text="🤝 Сотрудничество", callback_data="cat:collab")],
        [InlineKeyboardButton(text="📢 Реклама", callback_data="cat:ads")],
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
}

CATEGORY_PROMPTS = {
    "tech":   "🔧 <b>Техническая поддержка</b>\n\nОпиши проблему — что происходит, в каком разделе, если есть скриншот — прикрепи.",
    "collab": "🤝 <b>Сотрудничество</b>\n\nРасскажи о предложении — мы внимательно читаем каждое.",
    "ads":    "📢 <b>Реклама</b>\n\nОпиши формат, аудиторию и бюджет — ответим в ближайшее время.",
}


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
    await call.message.edit_text(
        CATEGORY_PROMPTS[cat] + "\n\n<i>Напиши своё сообщение ↓</i>",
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


if __name__ == "__main__":
    asyncio.run(main())
