from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, Message, TelegramObject, User as TgUser
from loguru import logger

from bot.filters.admin import ADMIN_ID
from db.models import FeatureEvent
from db.session import async_session_maker
from services.user_service import get_or_create_user, reset_daily_limits_if_needed

_MENU_FEATURES = {
    "💬 Чат": "chat",
    "🎯 Учиться": "learn_menu",
    "🎭 Практика": "practice_menu",
    "📚 Словарь": "vocab",
    "🛠 Инструменты": "tools",
}


def _callback_feature(cb: str) -> str | None:
    if cb.startswith("tools:open:"):
        return "tools_" + cb.rsplit(":", 1)[-1]
    if cb.startswith(("lesson:course_next:", "lesson:course_quiz:")):
        return "courses"
    if cb.startswith(("lesson:start:", "lesson:random", "lesson:weak")):
        return "lessons"
    if cb.startswith(("scenario:start:", "scenario:custom")):
        return "scenarios"
    return {
        "duel:open": "duel",
        "interview:open": "interview",
        "shadow:menu": "shadowing",
        "checkin:menu": "checkin",
        "checkin:start_direct": "checkin",
        "daily:menu": "daily",
        "practice:scenarios": "scenarios",
        "analytics:show": "analytics",
        "onboard:take_test": "level_test",
    }.get(cb)


async def _detect_feature(event: TelegramObject, data: dict[str, Any]) -> str | None:
    if isinstance(event, Message):
        if event.voice:
            return "voice"
        if event.forward_date:
            return "translate_reply"
        if event.text:
            feature = _MENU_FEATURES.get(event.text)
            if feature:
                return feature
            if not event.text.startswith("/"):
                state = data.get("state")
                # свободный текст вне FSM-сценария = сообщение в AI-чат
                if state is not None and await state.get_state() is None:
                    return "chat"
    elif isinstance(event, CallbackQuery) and event.data:
        return _callback_feature(event.data)
    return None


async def _track_feature(user_id: int, feature: str) -> None:
    try:
        async with async_session_maker() as session:
            session.add(FeatureEvent(user_id=user_id, feature=feature))
            await session.commit()
    except Exception as e:
        logger.warning(f"feature tracking failed: {e}")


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

            feature = await _detect_feature(event, data)
            if feature:
                await _track_feature(user.id, feature)

            return await handler(event, data)
