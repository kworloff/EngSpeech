from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup, KeyboardButton

MENU_BUTTONS = {"💬 Чат", "📚 Словарь", "💎 Тарифы", "👤 Профиль", "🎯 Уроки", "📅 Задания", "🎭 Сценарии", "ℹ️ Помощь", "🌍 Реальный English", "🛠 Инструменты"}


def main_menu() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="💬 Чат")],
            [KeyboardButton(text="🎯 Уроки"), KeyboardButton(text="🎭 Сценарии")],
            [KeyboardButton(text="📚 Словарь"), KeyboardButton(text="📅 Задания")],
            [KeyboardButton(text="🌍 Реальный English"), KeyboardButton(text="🛠 Инструменты")],
            [KeyboardButton(text="👤 Профиль"), KeyboardButton(text="💎 Тарифы")],
            [KeyboardButton(text="ℹ️ Помощь")],
        ],
        resize_keyboard=True,
        input_field_placeholder="Напиши что-нибудь по-английски...",
    )


def info_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📖 О боте — что я умею", callback_data="about:main")],
        [InlineKeyboardButton(text="📢 Наш канал", url="https://t.me/engspeechtg")],
        [InlineKeyboardButton(text="🆘 Написать в поддержку", url="https://t.me/EngSpeech_support_bot")],
        [InlineKeyboardButton(text="📄 Политика конфиденциальности", url="https://telegra.ph/Politika-konfidencialnosti-04-01-26")],
        [InlineKeyboardButton(text="📋 Пользовательское соглашение", url="https://telegra.ph/Polzovatelskoe-soglashenie-04-01-19")],
    ])


def about_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="🚀 Быстрый старт", callback_data="about:quickstart"),
            InlineKeyboardButton(text="🪙 Токены и тарифы", callback_data="about:tokens"),
        ],
        [
            InlineKeyboardButton(text="🛠 Инструменты", callback_data="about:tools"),
            InlineKeyboardButton(text="💡 Лайфхаки", callback_data="about:tips"),
        ],
        [InlineKeyboardButton(text="◀️ Назад", callback_data="about:back")],
    ])


def about_back_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="◀️ К разделам", callback_data="about:main")],
    ])


def onboarding_start() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅  Знаю свой уровень", callback_data="onboard:know_level", style="success")],
        [InlineKeyboardButton(text="🎯  Определить уровень тестом", callback_data="onboard:take_test", style="primary")],
        [InlineKeyboardButton(text="📖  О боте — что я умею", callback_data="about:main")],
    ])


def level_picker() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="A1 · Начинающий", callback_data="set_level:A1"),
            InlineKeyboardButton(text="A2 · Базовый", callback_data="set_level:A2"),
        ],
        [
            InlineKeyboardButton(text="B1 · Средний", callback_data="set_level:B1"),
            InlineKeyboardButton(text="B2 · Выше среднего", callback_data="set_level:B2"),
        ],
        [
            InlineKeyboardButton(text="C1 · Продвинутый", callback_data="set_level:C1"),
            InlineKeyboardButton(text="C2 · Мастер", callback_data="set_level:C2"),
        ],
    ])


def chat_actions() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="📚 Слова", callback_data="chat:vocab", style="primary"),
            InlineKeyboardButton(text="💡 Подробнее", callback_data="chat:explain"),
            InlineKeyboardButton(text="🔄 Иначе", callback_data="chat:rephrase"),
        ],
        [
            InlineKeyboardButton(text="🔤 Перевести слово", callback_data="chat:translate"),
            InlineKeyboardButton(text="💭 Я имел в виду...", callback_data="chat:clarify"),
        ],
        [
            InlineKeyboardButton(text="📊 Оценить сессию", callback_data="chat:assess"),
            InlineKeyboardButton(text="🆕 Новый диалог", callback_data="chat:newchat", style="danger"),
        ],
        [
            InlineKeyboardButton(text="🧹 Очистить чат", callback_data="chat:clear", style="danger"),
        ],
    ])


def upgrade_inline() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🪙 Купить токены (быстро)", callback_data="tokens:menu")],
            [InlineKeyboardButton(text="🏦 Подписка — СБП", callback_data="sub:sbp_menu", style="success")],
            [InlineKeyboardButton(text="⭐ Подписка — Stars", callback_data="sub:stars_menu", style="primary")],
            [InlineKeyboardButton(text="💳 Подписка — крипта", callback_data="sub:crypto_menu")],
        ]
    )


def upsell_nudge_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="💎 Посмотреть тарифы", callback_data="upsell:plans")],
        [InlineKeyboardButton(text="✖ Позже", callback_data="upsell:dismiss")],
    ])
