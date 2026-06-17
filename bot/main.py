import asyncio

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.redis import RedisStorage
from aiogram.types import BotCommand, BotCommandScopeDefault
from loguru import logger

from core.config import settings
from bot.filters.admin import ADMIN_ID
from bot.handlers import start, chat, voice, admin, test, vocabulary, promo, share, profile, lessons, payment, analytics, daily, scenarios, gift, tools, checkin, shadowing, interview, ielts, duel, translate_reply, about
from bot.middlewares.user_middleware import UserMiddleware
from bot.middlewares.limits_middleware import LimitsMiddleware
from bot.middlewares.maintenance_middleware import MaintenanceMiddleware
from services.ai_service import get_openrouter_balance
from services.scheduler import due_cards_loop, streak_reminder_loop, subscription_expiry_loop, weekly_report_loop, weekly_plan_loop, checkin_reminder_loop, review_notify_loop, free_upsell_loop, win_back_loop, hot_lead_loop

COMMANDS = [
    BotCommand(command="start",      description="🏠 Главное меню"),
    BotCommand(command="newchat",    description="🔄 Новый диалог"),
    BotCommand(command="assess",     description="📊 Оценить мой уровень"),
    BotCommand(command="resetlevel", description="🔁 Пройти тест заново"),
    BotCommand(command="promo",      description="🎟 Активировать промокод"),
    BotCommand(command="clear",      description="🧹 Очистить чат"),
    BotCommand(command="gift",       description="🎁 Активировать подарочный код"),
    BotCommand(command="crm",        description="🖥 Войти в панель управления"),
]


async def billing_check_loop(bot: Bot) -> None:
    """Checks OpenRouter balance every hour and alerts admin when low."""
    while True:
        await asyncio.sleep(3600)
        try:
            balance = await get_openrouter_balance()
            remaining = balance["remaining"]
            if remaining < settings.BILLING_ALERT_THRESHOLD:
                await bot.send_message(
                    ADMIN_ID,
                    f"⚠️ <b>OpenRouter: низкий баланс!</b>\n\n"
                    f"Остаток: <b>${remaining:.2f}</b>\n"
                    f"Использовано: ${balance['usage']:.2f} из ${balance['credits']:.2f}\n\n"
                    f"Порог алерта: ${settings.BILLING_ALERT_THRESHOLD:.2f}",
                )
        except Exception as e:
            logger.warning(f"Billing check failed: {e}")


async def main() -> None:
    bot = Bot(
        token=settings.BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    storage = RedisStorage.from_url(settings.REDIS_URL)
    dp = Dispatcher(storage=storage)

    dp.message.middleware(MaintenanceMiddleware())
    dp.message.middleware(UserMiddleware())
    dp.message.middleware(LimitsMiddleware())
    dp.callback_query.middleware(MaintenanceMiddleware())
    dp.callback_query.middleware(UserMiddleware())

    dp.include_router(payment.router)
    dp.include_router(gift.router)
    dp.include_router(admin.router)
    dp.include_router(test.router)
    dp.include_router(promo.router)
    dp.include_router(share.router)
    dp.include_router(profile.router)
    dp.include_router(analytics.router)
    dp.include_router(daily.router)
    dp.include_router(lessons.router)
    dp.include_router(tools.router)
    dp.include_router(checkin.router)
    dp.include_router(shadowing.router)
    dp.include_router(interview.router)
    dp.include_router(ielts.router)
    dp.include_router(duel.router)
    dp.include_router(translate_reply.router)
    dp.include_router(about.router)
    dp.include_router(scenarios.router)
    dp.include_router(start.router)
    dp.include_router(vocabulary.router)
    dp.include_router(voice.router)
    dp.include_router(chat.router)

    await bot.set_my_commands(COMMANDS, scope=BotCommandScopeDefault())

    @dp.startup()
    async def on_startup(bot: Bot) -> None:
        asyncio.create_task(billing_check_loop(bot))
        asyncio.create_task(due_cards_loop(bot))
        asyncio.create_task(streak_reminder_loop(bot))
        asyncio.create_task(subscription_expiry_loop(bot))
        asyncio.create_task(weekly_report_loop(bot))
        asyncio.create_task(weekly_plan_loop(bot))
        asyncio.create_task(checkin_reminder_loop(bot))
        asyncio.create_task(review_notify_loop(bot))
        asyncio.create_task(free_upsell_loop(bot))
        asyncio.create_task(win_back_loop(bot))
        asyncio.create_task(hot_lead_loop(bot))

    logger.info("Bot started")
    await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())


if __name__ == "__main__":
    asyncio.run(main())
