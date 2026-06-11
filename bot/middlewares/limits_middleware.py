from datetime import datetime, timezone
from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware
from aiogram.types import Message, TelegramObject

from bot.filters.admin import ADMIN_ID
from bot.keyboards.main_kb import upgrade_inline
from core.config import settings
from db.models import SubscriptionPlan, User
from services.funnel_service import log_event
from services.token_service import TOKEN_COSTS, deduct_tokens


def _free_limits(user: User) -> tuple[int, int]:
    """Return (text_limit, voice_limit) based on honeymoon period."""
    now = datetime.now(timezone.utc)
    created = user.created_at if user.created_at.tzinfo else user.created_at.replace(tzinfo=timezone.utc)
    days_old = (now - created).days
    if days_old < settings.HONEYMOON_DAYS:
        return settings.HONEYMOON_TEXT_LIMIT, settings.HONEYMOON_VOICE_LIMIT
    return settings.FREE_TEXT_LIMIT, settings.FREE_VOICE_LIMIT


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
        session = data.get("session")

        text_limit, voice_limit = _free_limits(user)

        if is_voice and user.voices_today >= voice_limit:
            cost = TOKEN_COSTS["voice"]
            if user.tokens >= cost and session:
                await deduct_tokens(session, user, "voice")
                await session.commit()
                return await handler(event, data)
            if session:
                await log_event(session, user.id, "paywall_seen")
                await session.commit()
            await event.answer(
                f"🔇 Лимит голосовых на сегодня исчерпан ({voice_limit}/день).\n\n"
                f"🪙 Нет токенов для продолжения.\n"
                "Купи пак токенов или оформи подписку 👇",
                reply_markup=upgrade_inline(),
            )
            return

        if not is_voice and event.text and not event.text.startswith("/"):
            if user.messages_today >= text_limit:
                cost = TOKEN_COSTS["text"]
                if user.tokens >= cost and session:
                    await deduct_tokens(session, user, "text")
                    await session.commit()
                    return await handler(event, data)
                if session:
                    await log_event(session, user.id, "paywall_seen")
                    await session.commit()
                await event.answer(
                    f"💬 Лимит сообщений на сегодня исчерпан ({text_limit}/день).\n\n"
                    f"🪙 Нет токенов для продолжения.\n"
                    "Купи пак токенов или оформи подписку 👇",
                    reply_markup=upgrade_inline(),
                )
                return

        return await handler(event, data)
