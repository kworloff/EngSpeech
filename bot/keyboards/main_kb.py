from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup, KeyboardButton, WebAppInfo

MINIAPP_URL = "https://engspeech.fun"

MENU_BUTTONS = {"💬 Чат", "📚 Словарь", "💎 Тарифы", "👤 Профиль", "🎯 Учиться", "🎭 Практика", "🛠 Инструменты", "ℹ️ Помощь"}


def miniapp_btn() -> InlineKeyboardButton:
    return InlineKeyboardButton(text="📱 Открыть приложение", web_app=WebAppInfo(url=MINIAPP_URL))


def main_menu() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="💬 Чат")],
            [KeyboardButton(text="🎯 Учиться"), KeyboardButton(text="🎭 Практика")],
            [KeyboardButton(text="📚 Словарь"), KeyboardButton(text="🛠 Инструменты")],
            [KeyboardButton(text="👤 Профиль"), KeyboardButton(text="💎 Тарифы")],
            [KeyboardButton(text="ℹ️ Помощь")],
        ],
        resize_keyboard=True,
        input_field_placeholder="Напиши что-нибудь по-английски...",
    )


def learn_menu_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📖 Курсы и уроки", callback_data="lesson:sections", style="primary")],
        [InlineKeyboardButton(text="📅 Задания + Чек-ин", callback_data="daily:menu")],
        [InlineKeyboardButton(text="💼 Mock Interview", callback_data="interview:open")],
        [InlineKeyboardButton(text="🔗 Урок из своего контента", callback_data="lesson:content")],
    ])


def practice_menu_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🎭 Ролевые сценарии", callback_data="practice:scenarios", style="primary")],
        [InlineKeyboardButton(text="🎙 Shadowing", callback_data="shadow:menu")],
    ])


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
        [InlineKeyboardButton(text="🎯  Пройти тест на уровень", callback_data="onboard:take_test", style="primary")],
        [InlineKeyboardButton(text="📖  О боте — что я умею", callback_data="about:main")],
        [miniapp_btn()],
    ])


def chat_actions() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="📚 Слова", callback_data="chat:vocab", style="primary"),
            InlineKeyboardButton(text="💡 Подробнее", callback_data="chat:explain"),
            InlineKeyboardButton(text="🆕 Новый диалог", callback_data="chat:newchat"),
        ],
        [
            InlineKeyboardButton(text="⋯ Ещё", callback_data="chat:more"),
        ],
    ])


def chat_more_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="🔄 Иначе", callback_data="chat:rephrase"),
            InlineKeyboardButton(text="🔤 Перевести слово", callback_data="chat:translate"),
        ],
        [
            InlineKeyboardButton(text="💭 Я имел в виду...", callback_data="chat:clarify"),
            InlineKeyboardButton(text="📊 Оценить сессию", callback_data="chat:assess"),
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
