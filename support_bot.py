"""
Бот поддержки EngSpeech.
- Пересылает сообщения пользователей администратору.
- Ответ администратора (reply на переадресованное сообщение) отправляется обратно пользователю.
"""

import asyncio
import logging
import os

from aiogram import Bot, Dispatcher, F
from aiogram.client.default import DefaultBotProperties
from aiogram.filters import CommandStart
from aiogram.types import Message

SUPPORT_BOT_TOKEN = os.getenv("SUPPORT_BOT_TOKEN", "")
ADMIN_ID = 2004663709

# message_id пересланного сообщения -> user_id отправителя
forwarded: dict[int, int] = {}

dp = Dispatcher()


@dp.message(CommandStart())
async def cmd_start(message: Message) -> None:
    await message.answer(
        "👋 Привет! Напиши своё сообщение — мы ответим в ближайшее время."
    )


@dp.message(F.chat.id == ADMIN_ID, F.reply_to_message)
async def admin_reply(message: Message, bot: Bot) -> None:
    original_id = forwarded.get(message.reply_to_message.message_id)
    if original_id is None:
        await message.answer("⚠️ Не удалось определить получателя.")
        return

    try:
        await bot.send_message(original_id, f"💬 <b>Поддержка:</b>\n\n{message.text or message.caption or ''}")
        await message.react([{"type": "emoji", "emoji": "✅"}])
    except Exception:
        await message.answer("⚠️ Не удалось доставить ответ пользователю.")


@dp.message(F.chat.type == "private")
async def user_message(message: Message, bot: Bot) -> None:
    user = message.from_user
    name = user.full_name
    username = f" (@{user.username})" if user.username else ""
    header = f"👤 <b>{name}</b>{username}\n🆔 <code>{user.id}</code>\n\n"

    try:
        if message.text:
            sent = await bot.send_message(ADMIN_ID, header + message.text)
        elif message.photo:
            sent = await bot.send_photo(ADMIN_ID, message.photo[-1].file_id, caption=header + (message.caption or ""))
        elif message.voice:
            sent = await bot.send_voice(ADMIN_ID, message.voice.file_id, caption=header)
        elif message.video:
            sent = await bot.send_video(ADMIN_ID, message.video.file_id, caption=header + (message.caption or ""))
        elif message.document:
            sent = await bot.send_document(ADMIN_ID, message.document.file_id, caption=header + (message.caption or ""))
        else:
            await message.answer("⚠️ Этот тип сообщений пока не поддерживается.")
            return

        forwarded[sent.message_id] = user.id
        await message.answer("✅ Сообщение передано. Мы ответим вам в ближайшее время.")
    except Exception as e:
        logging.error("Failed to forward message: %s", e)
        await message.answer("⚠️ Не удалось отправить сообщение. Попробуйте позже.")


async def main() -> None:
    logging.basicConfig(level=logging.INFO)
    bot = Bot(token=SUPPORT_BOT_TOKEN, default=DefaultBotProperties(parse_mode="HTML"))
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
