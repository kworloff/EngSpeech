from aiogram import F, Router
from aiogram.filters import CommandObject, CommandStart
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from bot.keyboards.main_kb import info_kb, level_picker, main_menu, onboarding_start, upgrade_inline, upsell_nudge_kb
from db.models import CefrLevel, User
from services.funnel_service import log_event
from services.xp_service import get_progress, initial_xp_for_level, progress_bar

router = Router()

LEVEL_DESCRIPTIONS = {
    "A1": ("Начинающий", "Знаю базовые слова и простые фразы"),
    "A2": ("Базовый", "Могу говорить на простые повседневные темы"),
    "B1": ("Средний", "Понимаю основное содержание, общаюсь с усилием"),
    "B2": ("Выше среднего", "Свободно общаюсь на большинство тем"),
    "C1": ("Продвинутый", "Говорю бегло и точно, понимаю сложные тексты"),
    "C2": ("Мастер", "Владею языком на уровне носителя"),
}

LEVEL_PATH = {
    "A1": "🔵 A1  ·  A2  ·  B1  ·  B2  ·  C1  ·  C2",
    "A2": "✅ A1  ·  🔵 A2  ·  B1  ·  B2  ·  C1  ·  C2",
    "B1": "✅ A1  ·  ✅ A2  ·  🔵 B1  ·  B2  ·  C1  ·  C2",
    "B2": "✅ A1  ·  ✅ A2  ·  ✅ B1  ·  🔵 B2  ·  C1  ·  C2",
    "C1": "✅ A1  ·  ✅ A2  ·  ✅ B1  ·  ✅ B2  ·  🔵 C1  ·  C2",
    "C2": "✅ A1  ·  ✅ A2  ·  ✅ B1  ·  ✅ B2  ·  ✅ C1  ·  🔵 C2",
}


@router.message(CommandStart())
async def cmd_start(
    message: Message,
    command: CommandObject,
    user: User,
    session: AsyncSession,
) -> None:
    # Deep-link: дуэль (приглашение от друга)
    if command.args and command.args.startswith("duel_"):
        try:
            duel_id = int(command.args[5:])
            await log_event(session, user.id, "start")
            await session.commit()
            from bot.handlers.duel import open_duel_acceptance
            await open_duel_acceptance(message, user, session, duel_id)
            return
        except (ValueError, TypeError):
            pass

    # Привязка реферера: только новые юзеры без уровня и без существующего реферера
    if command.args and command.args.startswith("ref_") and user.referred_by is None:
        try:
            ref_id = int(command.args[4:])
            if ref_id != user.id:
                ref_user = await session.get(User, ref_id)
                if ref_user:
                    user.referred_by = ref_id
                    await session.commit()
                    # Оповещение рефереру
                    try:
                        invitee = user.first_name
                        if user.username:
                            invitee += f" (@{user.username})"
                        await message.bot.send_message(
                            ref_id,
                            f"🎉 <b>Новый реферал!</b>\n\n"
                            f"<b>{invitee}</b> запустил бота по твоей ссылке.\n\n"
                            f"<i>Когда он оформит платную подписку — ты получишь +7 дней своего текущего плана.</i>",
                        )
                    except Exception:
                        pass
        except (ValueError, TypeError):
            pass

    await log_event(session, user.id, "start")
    await session.commit()

    if user.level == CefrLevel.UNKNOWN:
        await message.answer(
            "👋 <b>Добро пожаловать в EngSpeech</b> 🇬🇧\n"
            "\n"
            "Твой AI-репетитор английского языка.\n\n"
            "🗣  Разговорная практика с живым диалогом\n"
            "✍️  Исправление ошибок в реальном времени\n"
            "📚  Умный словарь с интервальным повторением\n"
            "📈  Уровни A1 → C2\n\n"
            "Поддержка: @EngSpeech_support_bot\n\n"
            "Используя бота, вы соглашаетесь с "
            "<a href=\"https://telegra.ph/Polzovatelskoe-soglashenie-04-01-19\">Пользовательским соглашением</a>"
            " и "
            "<a href=\"https://telegra.ph/Politika-konfidencialnosti-04-01-26\">Политикой конфиденциальности</a>.\n\n"
            "Для начала определим твой уровень:",
            reply_markup=onboarding_start(),
        )
    else:
        title, _ = LEVEL_DESCRIPTIONS.get(user.level, ("—", ""))
        path = LEVEL_PATH.get(user.level, "")
        await message.answer(
            f"👋 <b>С возвращением, {user.first_name}!</b>\n"
            "\n"
            f"<b>{user.level} · {title}</b>\n"
            f"{path}\n\n"
            f"⚡️ XP — <b>{user.xp}</b>   🔥 Стрик — <b>{user.streak} дн.</b>\n\n"
            "Выбери раздел в меню ниже 👇",
            reply_markup=main_menu(),
        )


@router.callback_query(F.data == "onboard:know_level")
async def onboard_know_level(call: CallbackQuery) -> None:
    await call.message.edit_text(
        "📊 <b>Выбери свой уровень английского</b>\n"
        "\n"
        "A1  ·  Начинающий\n"
        "A2  ·  Базовый\n"
        "B1  ·  Средний\n"
        "B2  ·  Выше среднего\n"
        "C1  ·  Продвинутый\n"
        "C2  ·  Мастер\n",
        reply_markup=level_picker(),
    )



@router.callback_query(F.data.startswith("set_level:"))
async def set_level(call: CallbackQuery, user: User, session: AsyncSession) -> None:
    level = call.data.split(":")[1]
    user.level = level
    user.xp = max(user.xp, initial_xp_for_level(level))
    await log_event(session, user.id, "onboarding_complete")
    await session.commit()

    title, desc = LEVEL_DESCRIPTIONS.get(level, ("—", ""))
    path = LEVEL_PATH.get(level, "")

    await call.message.edit_text(
        f"✅ <b>Уровень установлен</b>\n"
        "\n"
        f"<b>{level} · {title}</b>\n"
        f"<i>{desc}</i>\n\n"
        f"{path}"
    )
    await call.message.answer(
        "🚀 <b>Всё готово! Добро пожаловать.</b>\n"
        "\n"
        "💬  <b>Чат</b> — живой диалог с AI на английском\n"
        "📚  <b>Словарь</b> — слова с умными карточками\n"
        "📊  <b>Прогресс</b> — твоя статистика и рост\n"
        "💎  <b>Тарифы</b> — расширенные возможности\n\n"
        "Просто напиши что-нибудь по-английски 👇",
        reply_markup=main_menu(),
    )


# ── Menu button handlers ───────────────────────────────────────────────────────

@router.message(F.text == "💬 Чат")
async def menu_chat(message: Message, user: User) -> None:
    if user.level == CefrLevel.UNKNOWN:
        await message.answer("Сначала определи уровень — нажми /start")
        return
    title, _ = LEVEL_DESCRIPTIONS.get(user.level, ("—", ""))
    await message.answer(
        f"💬 <b>Режим диалога</b>\n"
        "\n"
        f"Уровень: <b>{user.level} · {title}</b>\n\n"
        "Напиши что-нибудь по-английски — и мы начнём.\n"
        "<i>Хочешь говорить на конкретную тему? Напиши её по-русски</i> — например: <b>Путешествия</b>, <b>Работа</b>, <b>Хобби</b>."
    )




@router.message(F.text == "ℹ️ Помощь")
async def menu_info(message: Message) -> None:
    await message.answer(
        "ℹ️ <b>Информация</b>\n\n"
        "Здесь вы найдёте документы и поддержку.",
        reply_markup=info_kb(),
    )


@router.message(F.text == "💎 Тарифы")
async def menu_premium(message: Message, user: User, session: AsyncSession) -> None:
    await log_event(session, user.id, "paywall_seen")
    await session.commit()
    plan_labels = {
        "free": "🆓 Бесплатный",
        "basic": "⭐ Basic",
        "pro": "🚀 Pro",
        "premium": "💎 Premium",
    }
    current_label = plan_labels.get(user.subscription, user.subscription)
    await message.answer(
        "💎 <b>Тарифы EngSpeech</b>\n"
        "\n"
        f"Твой план: <b>{current_label}</b>\n\n"
        "⭐  <b>Basic · 150 ₽ / мес</b>\n"
        "    160 сообщений + 40 голосовых в день\n\n"
        "🚀  <b>Pro · 250 ₽ / мес</b>\n"
        "    Безлимит · GPT-5.4-nano · Персональная память\n\n"
        "💎  <b>Premium · 499 ₽ / мес</b>\n"
        "    Всё из Pro + Аналитика + Приоритетный ответ\n\n"
        "<i>Принимаем СБП, Telegram Stars и криптовалюту</i>\n",
        reply_markup=upgrade_inline(),
    )


@router.callback_query(F.data == "upsell:plans")
async def cb_upsell_plans(call: CallbackQuery, user: User, session: AsyncSession) -> None:
    try:
        await call.answer()
        await call.message.edit_reply_markup(reply_markup=None)
    except Exception:
        pass
    await log_event(session, user.id, "paywall_seen")
    await session.commit()
    plan_labels = {
        "free": "🆓 Бесплатный",
        "basic": "⭐ Basic",
        "pro": "🚀 Pro",
        "premium": "💎 Premium",
    }
    await call.message.answer(
        "💎 <b>Тарифы EngSpeech</b>\n\n"
        "⭐  <b>Basic · 150 ₽ / мес</b>\n"
        "    160 сообщений + 40 голосовых в день\n\n"
        "🚀  <b>Pro · 250 ₽ / мес</b>\n"
        "    Безлимит · GPT-5.4-nano · Персональная память\n\n"
        "💎  <b>Premium · 499 ₽ / мес</b>\n"
        "    Всё из Pro + Аналитика + Приоритетный ответ\n\n"
        "<i>Принимаем СБП, Telegram Stars и криптовалюту</i>",
        reply_markup=upgrade_inline(),
    )


@router.callback_query(F.data == "upsell:dismiss")
async def cb_upsell_dismiss(call: CallbackQuery) -> None:
    try:
        await call.answer()
        await call.message.delete()
    except Exception:
        pass
