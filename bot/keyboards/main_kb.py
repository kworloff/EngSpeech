from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup, KeyboardButton, WebAppInfo
from bot.texts.strings import all_variants, t

MINIAPP_URL = "https://engspeech.fun"

# All possible menu button texts across all languages — used to detect menu taps
MENU_BUTTONS: set[str] = (
    all_variants("menu_chat") | all_variants("menu_learn") | all_variants("menu_practice") |
    all_variants("menu_vocab") | all_variants("menu_tools") | all_variants("menu_profile") |
    all_variants("menu_plans") | all_variants("menu_help")
)


def miniapp_btn() -> InlineKeyboardButton:
    return InlineKeyboardButton(text="📱 Открыть приложение", web_app=WebAppInfo(url=MINIAPP_URL))


def main_menu(lang: str = "ru") -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=t(lang, "menu_chat"))],
            [KeyboardButton(text=t(lang, "menu_learn")), KeyboardButton(text=t(lang, "menu_practice"))],
            [KeyboardButton(text=t(lang, "menu_vocab")), KeyboardButton(text=t(lang, "menu_tools"))],
            [KeyboardButton(text=t(lang, "menu_profile")), KeyboardButton(text=t(lang, "menu_plans"))],
            [KeyboardButton(text=t(lang, "menu_help"))],
        ],
        resize_keyboard=True,
        input_field_placeholder=t(lang, "menu_placeholder"),
    )


def learn_menu_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📖 Курсы и уроки", callback_data="lesson:sections", style="primary")],
        [InlineKeyboardButton(text="📅 Задания + Чек-ин", callback_data="daily:menu")],
        [InlineKeyboardButton(text="💼 Mock Interview", callback_data="interview:open")],
        [InlineKeyboardButton(text="🎓 IELTS Speaking Practice", callback_data="ielts:open")],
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
        [InlineKeyboardButton(text="❓ Частые вопросы", callback_data="about:faq")],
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
        [InlineKeyboardButton(text="❓ Частые вопросы", callback_data="about:faq")],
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
            [InlineKeyboardButton(text="🏦 Оформить Pro — СБП", callback_data="sub:sbp_menu", style="success")],
            [InlineKeyboardButton(text="⭐ Оформить Pro — Stars", callback_data="sub:stars_menu", style="primary")],
            [InlineKeyboardButton(text="💳 Оформить Pro — крипта", callback_data="sub:crypto_menu")],
            [InlineKeyboardButton(text="🪙 Не готов к подписке? Купить токены", callback_data="tokens:menu")],
        ]
    )


def upsell_nudge_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="💎 Посмотреть тарифы", callback_data="upsell:plans")],
        [InlineKeyboardButton(text="✖ Позже", callback_data="upsell:dismiss")],
    ])
