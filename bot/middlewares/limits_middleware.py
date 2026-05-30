from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware
from aiogram.types import Message, TelegramObject

from core.config import settings
from db.models import SubscriptionPlan, User
from bot.filters.admin import ADMIN_ID
from bot.keyboards.main_kb import upgrade_inline


class LimitsMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        user: User | None = data.get("user")

        if user is None or user.id == ADMIN_ID or user.subscription != SubscriptionPlan.FREE:
            return await handler(event, data)

        if not isinstance(event, Message):
            return await handler(event, data)

        is_voice = event.voice is not None

        if is_voice and user.voices_today >= settings.FREE_VOICE_LIMIT:
            await event.answer(
                f"🔇 Лимит голосовых на сегодня исчерпан ({settings.FREE_VOICE_LIMIT}/день).\n"
                "Обновись до Premium — там безлимит! 👇",
                reply_markup=upgrade_inline(),
            )
            return

        if not is_voice and event.text and not event.text.startswith("/"):
            if user.messages_today >= settings.FREE_TEXT_LIMIT:
                await event.answer(
                    f"💬 Лимит сообщений на сегодня исчерпан ({settings.FREE_TEXT_LIMIT}/день).\n"
                    "Обновись до Premium — там безлимит! 👇",
                    reply_markup=upgrade_inline(),
                )
                return

        return await handler(event, data)
