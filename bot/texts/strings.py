"""
Localised UI strings for the bot.

Usage:
    from bot.texts.strings import t, LANGS, lang_name
    text = t(user.native_lang, "welcome")
"""

LANGS: dict[str, str] = {
    "ru": "🇷🇺 Русский",
    "uk": "🇺🇦 Українська",
    "be": "🇧🇾 Беларуская",
    "kk": "🇰🇿 Қазақша",
    "ro": "🇲🇩 Română",
    "uz": "🇺🇿 O'zbek",
}

# Maps Telegram language_code → our native_lang code
TG_LANG_MAP: dict[str, str] = {
    "uk": "uk",
    "be": "be",
    "kk": "kk",
    "ro": "ro",
    "uz": "uz",
}

# Full language name in target language (for AI prompts)
LANG_FULL: dict[str, str] = {
    "ru": "Russian",
    "uk": "Ukrainian",
    "be": "Belarusian",
    "kk": "Kazakh",
    "ro": "Romanian (Moldovan)",
    "uz": "Uzbek",
}

_STRINGS: dict[str, dict[str, str]] = {

    # ── Language selection ────────────────────────────────────────────────────
    "choose_lang": {
        "ru": "🌍 На каком языке тебе удобнее учить английский?",
        "uk": "🌍 Якою мовою тобі зручніше вчити англійську?",
        "be": "🌍 На якой мове табе зручней вучыць англійскую?",
        "kk": "🌍 Ағылшынды қай тілде үйренгіңіз келеді?",
        "ro": "🌍 În ce limbă preferi să înveți engleza?",
        "uz": "🌍 Ingliz tilini qaysi tilda o'rganmoqchisiz?",
    },
    "lang_saved": {
        "ru": "✅ Язык сохранён!",
        "uk": "✅ Мову збережено!",
        "be": "✅ Мова захавана!",
        "kk": "✅ Тіл сақталды!",
        "ro": "✅ Limba salvată!",
        "uz": "✅ Til saqlandi!",
    },

    # ── Welcome / onboarding ──────────────────────────────────────────────────
    "welcome": {
        "ru": (
            "👋 Привет! Я <b>EngSpeech</b> — твой AI-репетитор английского.\n\n"
            "Помогу говорить свободно, исправлю ошибки и сделаю учёбу живой — "
            "через диалог, а не зубрёжку.\n\n"
            "Давай начнём с определения твоего уровня!"
        ),
        "uk": (
            "👋 Привіт! Я <b>EngSpeech</b> — твій AI-репетитор англійської.\n\n"
            "Допоможу говорити вільно, виправлю помилки і зроблю навчання живим — "
            "через діалог, а не зубріння.\n\n"
            "Давай почнемо з визначення твого рівня!"
        ),
        "be": (
            "👋 Прывітанне! Я <b>EngSpeech</b> — твой AI-рэпетытар англійскай.\n\n"
            "Дапамагу размаўляць свабодна, выправлю памылкі і зраблю вучобу жывой — "
            "праз дыялог, а не зубрэжку.\n\n"
            "Давай пачнём з вызначэння твайго ўзроўню!"
        ),
        "kk": (
            "👋 Сәлем! Мен <b>EngSpeech</b> — сіздің AI ағылшын тіл мұғалімзіңіз.\n\n"
            "Еркін сөйлеуге көмектесемін, қателерді түзетемін — "
            "диалог арқылы, жаттамай.\n\n"
            "Деңгейіңізді анықтаудан бастайық!"
        ),
        "ro": (
            "👋 Salut! Sunt <b>EngSpeech</b> — tutorul tău AI de engleză.\n\n"
            "Te voi ajuta să vorbești liber, voi corecta greșelile — "
            "prin dialog, nu memorare.\n\n"
            "Să începem cu determinarea nivelului tău!"
        ),
        "uz": (
            "👋 Salom! Men <b>EngSpeech</b> — sizning AI ingliz tili o'qituvchingizman.\n\n"
            "Erkin gaprishga yordam beraman, xatolarni to'g'rilayman — "
            "dialog orqali, yodlashsiz.\n\n"
            "Darajangizni aniqlashdan boshlaymiz!"
        ),
    },

    # ── Main menu buttons ─────────────────────────────────────────────────────
    "btn_chat":       {"ru": "💬 Чат", "uk": "💬 Чат", "be": "💬 Чат",
                       "kk": "💬 Чат", "ro": "💬 Chat", "uz": "💬 Chat"},
    "btn_vocab":      {"ru": "📚 Словарь", "uk": "📚 Словник", "be": "📚 Слоўнік",
                       "kk": "📚 Сөздік", "ro": "📚 Vocabular", "uz": "📚 Lug'at"},
    "btn_progress":   {"ru": "📊 Прогресс", "uk": "📊 Прогрес", "be": "📊 Прагрэс",
                       "kk": "📊 Прогресс", "ro": "📊 Progres", "uz": "📊 Jarayon"},
    "btn_plans":      {"ru": "💎 Тарифы", "uk": "💎 Тарифи", "be": "💎 Тарыфы",
                       "kk": "💎 Тарифтер", "ro": "💎 Planuri", "uz": "💎 Tariflar"},
    "btn_profile":    {"ru": "👤 Профиль", "uk": "👤 Профіль", "be": "👤 Профіль",
                       "kk": "👤 Профиль", "ro": "👤 Profil", "uz": "👤 Profil"},
    "btn_practice":   {"ru": "🎭 Практика", "uk": "🎭 Практика", "be": "🎭 Практыка",
                       "kk": "🎭 Практика", "ro": "🎭 Practică", "uz": "🎭 Amaliyot"},
    "btn_learn":      {"ru": "🎯 Учиться", "uk": "🎯 Навчатися", "be": "🎯 Вучыцца",
                       "kk": "🎯 Оқу", "ro": "🎯 Studiu", "uz": "🎯 O'rganish"},

    # ── Limits ────────────────────────────────────────────────────────────────
    "limit_reached": {
        "ru": "⚠️ Достигнут дневной лимит сообщений.",
        "uk": "⚠️ Досягнуто денний ліміт повідомлень.",
        "be": "⚠️ Дасягнуты дзённы ліміт паведамленняў.",
        "kk": "⚠️ Күнделікті хабарлама лимиті толды.",
        "ro": "⚠️ Limita zilnică de mesaje a fost atinsă.",
        "uz": "⚠️ Kunlik xabar limitiga yetildi.",
    },

    # ── Profile ───────────────────────────────────────────────────────────────
    "btn_change_lang": {
        "ru": "🌍 Язык обучения",
        "uk": "🌍 Мова навчання",
        "be": "🌍 Мова навучання",
        "kk": "🌍 Оқыту тілі",
        "ro": "🌍 Limba de studiu",
        "uz": "🌍 O'qitish tili",
    },

    # ── Menu button labels (reply keyboard) ───────────────────────────────────
    "menu_chat":        {"ru": "💬 Чат",         "uk": "💬 Чат",         "be": "💬 Чат",
                         "kk": "💬 Чат",         "ro": "💬 Chat",        "uz": "💬 Chat"},
    "menu_learn":       {"ru": "🎯 Учиться",      "uk": "🎯 Навчатися",   "be": "🎯 Вучыцца",
                         "kk": "🎯 Оқу",          "ro": "🎯 Studiu",      "uz": "🎯 O'rganish"},
    "menu_practice":    {"ru": "🎭 Практика",     "uk": "🎭 Практика",    "be": "🎭 Практыка",
                         "kk": "🎭 Практика",     "ro": "🎭 Practică",    "uz": "🎭 Amaliyot"},
    "menu_vocab":       {"ru": "📚 Словарь",      "uk": "📚 Словник",     "be": "📚 Слоўнік",
                         "kk": "📚 Сөздік",       "ro": "📚 Vocabular",   "uz": "📚 Lug'at"},
    "menu_tools":       {"ru": "🛠 Инструменты",  "uk": "🛠 Інструменти", "be": "🛠 Інструменты",
                         "kk": "🛠 Құралдар",     "ro": "🛠 Instrumente", "uz": "🛠 Vositalar"},
    "menu_profile":     {"ru": "👤 Профиль",      "uk": "👤 Профіль",     "be": "👤 Профіль",
                         "kk": "👤 Профиль",      "ro": "👤 Profil",      "uz": "👤 Profil"},
    "menu_plans":       {"ru": "💎 Тарифы",       "uk": "💎 Тарифи",      "be": "💎 Тарыфы",
                         "kk": "💎 Тарифтер",     "ro": "💎 Planuri",     "uz": "💎 Tariflar"},
    "menu_help":        {"ru": "ℹ️ Помощь",       "uk": "ℹ️ Допомога",    "be": "ℹ️ Дапамога",
                         "kk": "ℹ️ Көмек",        "ro": "ℹ️ Ajutor",      "uz": "ℹ️ Yordam"},
    "menu_placeholder": {
        "ru": "Напиши что-нибудь по-английски...",
        "uk": "Напиши щось англійською...",
        "be": "Напішы нешта па-ангельску...",
        "kk": "Ағылшынша бірдеңе жаз...",
        "ro": "Scrie ceva în engleză...",
        "uz": "Inglizcha nimadir yoz...",
    },

    # ── Generic ───────────────────────────────────────────────────────────────
    "error_generic": {
        "ru": "😕 Что-то пошло не так. Попробуй ещё раз.",
        "uk": "😕 Щось пішло не так. Спробуй ще раз.",
        "be": "😕 Нешта пайшло не так. Паспрабуй яшчэ раз.",
        "kk": "😕 Бірдеңе дұрыс болмады. Қайталап көріңіз.",
        "ro": "😕 Ceva nu a mers bine. Încearcă din nou.",
        "uz": "😕 Nimadir noto'g'ri ketdi. Qaytadan urinib ko'ring.",
    },
}


def t(lang: str, key: str) -> str:
    """Return localised string. Falls back to Russian if key/lang missing."""
    return _STRINGS.get(key, {}).get(lang) or _STRINGS.get(key, {}).get("ru", key)


def all_variants(key: str) -> set[str]:
    """Return all language variants of a menu button (for F.text filters)."""
    return set(_STRINGS.get(key, {}).values())


def lang_name(code: str) -> str:
    """Return display name for a language code."""
    return LANGS.get(code, LANGS["ru"])


def ai_lang_instruction(native_lang: str) -> str:
    """Returns instruction to inject into AI prompts for explanation language."""
    if native_lang == "ru":
        return "in Russian"
    full = LANG_FULL.get(native_lang, "Russian")
    return f"in {full}"
