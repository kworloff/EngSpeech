from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, Message, TelegramObject

from bot.filters.admin import ADMIN_ID
from services.context_store import _r

MAINTENANCE_KEY = "maintenance:active"


async def is_maintenance() -> bool:
    return await _r().exists(MAINTENANCE_KEY) == 1


class MaintenanceMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        from_user = getattr(event, "from_user", None)
        if from_user and from_user.id == ADMIN_ID:
            return await handler(event, data)

        if not await is_maintenance():
            return await handler(event, data)

        if isinstance(event, Message):
            # Пропускаем /maintenance_off на случай если что-то пошло не так
            if event.text and event.text.strip().startswith("/maintenance"):
                return await handler(event, data)
            await event.answer(
                "🔧 <b>Бот на техническом обслуживании</b>\n\n"
                "Мы уже работаем над обновлением — скоро всё будет готово.\n"
                "Время твоей подписки <b>заморожено</b> и не сгорает во время простоя.\n\n"
                "<i>Мы уведомим тебя как только бот снова заработает.</i>"
            )
        elif isinstance(event, CallbackQuery):
            await event.answer(
                "🔧 Бот на техобслуживании. Подожди немного — уведомим когда всё готово.",
                show_alert=True,
            )

        return None
