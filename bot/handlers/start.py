from aiogram import F, Router
from aiogram.filters import CommandStart
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from bot.keyboards.main_kb import level_picker, main_menu, onboarding_start, upgrade_inline
from db.models import CefrLevel, User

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
async def cmd_start(message: Message, user: User) -> None:
    if user.level == CefrLevel.UNKNOWN:
        await message.answer(
            "👋 <b>Добро пожаловать в EngSpeech</b>\n"
            "\n"
            "Твой личный AI-репетитор английского языка.\n\n"
            "🗣  Разговорная практика с живым диалогом\n"
            "✍️  Исправление ошибок в реальном времени\n"
            "📚  Умный словарь с интервальным повторением\n"
            "📈  Отслеживание прогресса по уровням CEFR\n\n"
            "\n"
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
        "Просто напиши что-нибудь по-английски.\n"
        "<i>После каждого ответа получишь исправления ошибок.</i>"
    )


@router.message(F.text == "📚 Словарь")
async def menu_vocabulary(message: Message) -> None:
    await message.answer(
        "📚 <b>Мой словарь</b>\n"
        "\n"
        "Здесь хранятся твои слова с карточками\n"
        "для интервального повторения.\n\n"
        "<i>⏳ Раздел в разработке — скоро появится!</i>"
    )


@router.message(F.text == "📊 Прогресс")
async def menu_progress(message: Message, user: User) -> None:
    title, desc = LEVEL_DESCRIPTIONS.get(user.level, ("—", "—"))
    path = LEVEL_PATH.get(user.level, "")
    await message.answer(
        "📊 <b>Мой прогресс</b>\n\n"
        f"🎓 <b>{user.level} · {title}</b>\n"
        f"<i>{desc}</i>\n\n"
        f"{path}\n\n"
        f"⚡️ XP · <b>{user.xp}</b>   "
        f"🔥 Стрик · <b>{user.streak}</b> дн.   "
        f"💬 Сегодня · <b>{user.messages_today}</b>"
    )


@router.message(F.text == "💎 Тарифы")
async def menu_premium(message: Message, user: User) -> None:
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
        "⭐  <b>Basic · 299 ₽/мес</b>\n"
        "    200 сообщений + 50 голосовых в день\n\n"
        "🚀  <b>Pro · 499 ₽/мес</b>\n"
        "    Безлимит · GPT-4o · Персональная программа\n\n"
        "💎  <b>Premium · 999 ₽/мес</b>\n"
        "    Всё из Pro + Аналитика + Приоритетный ответ\n\n"
        "",
        reply_markup=upgrade_inline(),
    )
