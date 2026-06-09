from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware
from aiogram.types import TelegramObject, User as TgUser

from bot.filters.admin import ADMIN_ID
from db.session import async_session_maker
from services.user_service import get_or_create_user, reset_daily_limits_if_needed


class UserMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        tg_user: TgUser | None = data.get("event_from_user")
        if tg_user is None:
            return await handler(event, data)

        async with async_session_maker() as session:
            user = await get_or_create_user(
                session=session,
                telegram_id=tg_user.id,
                username=tg_user.username,
                first_name=tg_user.first_name,
                language_code=tg_user.language_code,
            )
            await reset_daily_limits_if_needed(session, user)

            # User reached us → они нас явно разблокировали (если были помечены)
            if user.is_blocked:
                user.is_blocked = False
                user.blocked_at = None
                await session.commit()

            if user.is_banned and tg_user.id != ADMIN_ID:
                if hasattr(event, "answer"):
                    await event.answer("🚫 Ваш аккаунт заблокирован. Обратитесь в поддержку.")
                elif hasattr(event, "message") and event.message:
                    await event.message.answer("🚫 Ваш аккаунт заблокирован. Обратитесь в поддержку.")
                return

            data["user"] = user
            data["session"] = session
            return await handler(event, data)
