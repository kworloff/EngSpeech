from aiogram.filters import BaseFilter
from aiogram.types import TelegramObject

ADMIN_ID = 988329138


class IsAdmin(BaseFilter):
    async def __call__(self, event: TelegramObject) -> bool:
        user = getattr(event, "from_user", None)
        return user is not None and user.id == ADMIN_ID
