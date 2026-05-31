import asyncio

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.redis import RedisStorage
from aiogram.types import BotCommand, BotCommandScopeDefault
from loguru import logger

from core.config import settings
from bot.handlers import start, chat, admin, test, vocabulary, promo, share, profile, lessons
from bot.middlewares.user_middleware import UserMiddleware
from bot.middlewares.limits_middleware import LimitsMiddleware

COMMANDS = [
    BotCommand(command="start",      description="🏠 Главное меню"),
    BotCommand(command="newchat",    description="🔄 Новый диалог"),
    BotCommand(command="assess",     description="📊 Оценить мой уровень"),
    BotCommand(command="resetlevel", description="🔁 Пройти тест заново"),
    BotCommand(command="promo",      description="🎟 Активировать промокод"),
]


async def main() -> None:
    bot = Bot(
        token=settings.BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    storage = RedisStorage.from_url(settings.REDIS_URL)
    dp = Dispatcher(storage=storage)

    dp.message.middleware(UserMiddleware())
    dp.message.middleware(LimitsMiddleware())
    dp.callback_query.middleware(UserMiddleware())

    dp.include_router(admin.router)
    dp.include_router(test.router)
    dp.include_router(promo.router)
    dp.include_router(share.router)
    dp.include_router(profile.router)
    dp.include_router(lessons.router)
    dp.include_router(start.router)
    dp.include_router(vocabulary.router)
    dp.include_router(chat.router)

    await bot.set_my_commands(COMMANDS, scope=BotCommandScopeDefault())

    logger.info("Bot started")
    await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())


if __name__ == "__main__":
    asyncio.run(main())
