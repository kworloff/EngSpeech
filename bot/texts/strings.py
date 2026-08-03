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
    "kk": "Kazakh (Cyrillic script only — never use Latin Kazakh)",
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
            "👋 Привет! Я <b>EngSpeech</b> — AI-репетитор, с которым ты <b>говоришь</b> "
            "по-английски вместо того, чтобы зубрить правила.\n\n"
            "Подойдёт, если хочешь свободно говорить — для работы, поездок или себя — "
            "но нет времени/денег на репетитора и лень откладывать разговорную практику.\n\n"
            "Отвечаю текстом и голосом 24/7, разбираю каждую ошибку, подстраиваюсь под твой уровень.\n\n"
            "Бесплатный тест уровня — 2 минуты, дальше сразу первый диалог 👇"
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

    # ── Vocabulary menu ───────────────────────────────────────────────────────
    "vocab_menu": {
        "ru": "📚 <b>Мой словарь</b>\n\nСлов сохранено: <b>{count}</b>{due}\n\n<i>Используй кнопки ниже для управления словарём.</i>",
        "uk": "📚 <b>Мій словник</b>\n\nСлів збережено: <b>{count}</b>{due}\n\n<i>Використовуй кнопки нижче для керування словником.</i>",
        "be": "📚 <b>Мой слоўнік</b>\n\nСлоў захавана: <b>{count}</b>{due}\n\n<i>Выкарыстоўвай кнопкі ніжэй для кіравання слоўнікам.</i>",
        "kk": "📚 <b>Менің сөздігім</b>\n\nСақталған сөздер: <b>{count}</b>{due}\n\n<i>Сөздікті басқару үшін төмендегі батырмаларды қолданыңыз.</i>",
        "ro": "📚 <b>Vocabularul meu</b>\n\nCuvinte salvate: <b>{count}</b>{due}\n\n<i>Folosește butoanele de mai jos pentru gestionarea vocabularului.</i>",
        "uz": "📚 <b>Mening lug'atim</b>\n\nSaqlangan so'zlar: <b>{count}</b>{due}\n\n<i>Lug'atni boshqarish uchun quyidagi tugmalardan foydalaning.</i>",
    },
    "vocab_due": {
        "ru": "  |  🔔 к повторению: <b>{n}</b>",
        "uk": "  |  🔔 до повторення: <b>{n}</b>",
        "be": "  |  🔔 да паўтарэння: <b>{n}</b>",
        "kk": "  |  🔔 қайталауға: <b>{n}</b>",
        "ro": "  |  🔔 de repetat: <b>{n}</b>",
        "uz": "  |  🔔 takrorlashga: <b>{n}</b>",
    },

    # ── Profile keyboard ──────────────────────────────────────────────────────
    "pf_share":     {"ru": "🔗 Поделиться ссылкой", "uk": "🔗 Поділитися посиланням", "be": "🔗 Падзяліцца спасылкай",
                     "kk": "🔗 Сілтемемен бөлісу", "ro": "🔗 Distribuie linkul", "uz": "🔗 Havolani ulashish"},
    "pf_copy":      {"ru": "📋 Скопировать ссылку", "uk": "📋 Скопіювати посилання", "be": "📋 Скапіяваць спасылку",
                     "kk": "📋 Сілтемені көшіру", "ro": "📋 Copiază linkul", "uz": "📋 Havolani nusxalash"},
    "pf_tokens":    {"ru": "🪙 Купить токены", "uk": "🪙 Купити токени", "be": "🪙 Купіць токены",
                     "kk": "🪙 Токендер сатып алу", "ro": "🪙 Cumpără tokeni", "uz": "🪙 Token sotib olish"},
    "pf_gift":      {"ru": "🎁 Подарить подписку другу", "uk": "🎁 Подарувати підписку другу", "be": "🎁 Падарыць падпіску сябру",
                     "kk": "🎁 Досқа жазылым сыйлау", "ro": "🎁 Dăruiește un abonament", "uz": "🎁 Do'stga obuna sovg'a qilish"},
    "pf_notify_on":  {"ru": "🔔 Уведомления: вкл", "uk": "🔔 Сповіщення: увімк", "be": "🔔 Апавяшчэнні: укл",
                      "kk": "🔔 Хабарламалар: қосулы", "ro": "🔔 Notificări: pornit", "uz": "🔔 Bildirishnomalar: yoniq"},
    "pf_notify_off": {"ru": "🔕 Уведомления: выкл", "uk": "🔕 Сповіщення: вимк", "be": "🔕 Апавяшчэнні: выкл",
                      "kk": "🔕 Хабарламалар: өшірулі", "ro": "🔕 Notificări: oprit", "uz": "🔕 Bildirishnomalar: o'chiq"},
    "pf_story":     {"ru": "📸 Карточка прогресса", "uk": "📸 Картка прогресу", "be": "📸 Картка прагрэсу",
                     "kk": "📸 Прогресс картасы", "ro": "📸 Card de progres", "uz": "📸 Jarayon kartasi"},
    "pf_subscribe": {"ru": "💎 Оформить подписку", "uk": "💎 Оформити підписку", "be": "💎 Аформіць падпіску",
                     "kk": "💎 Жазылымды рәсімдеу", "ro": "💎 Abonează-te", "uz": "💎 Obuna bo'lish"},
    "notify_alert_on":  {"ru": "Уведомления включены 🔔", "uk": "Сповіщення увімкнено 🔔", "be": "Апавяшчэнні ўключаны 🔔",
                         "kk": "Хабарламалар қосылды 🔔", "ro": "Notificări pornite 🔔", "uz": "Bildirishnomalar yoqildi 🔔"},
    "notify_alert_off": {"ru": "Уведомления выключены 🔕", "uk": "Сповіщення вимкнено 🔕", "be": "Апавяшчэнні выключаны 🔕",
                         "kk": "Хабарламалар өшірілді 🔕", "ro": "Notificări oprite 🔕", "uz": "Bildirishnomalar o'chirildi 🔕"},
    "copy_ref": {
        "ru": "🔗 Твоя реферальная ссылка:\n\n<code>{link}</code>\n\n<i>Нажми на ссылку чтобы скопировать</i>",
        "uk": "🔗 Твоє реферальне посилання:\n\n<code>{link}</code>\n\n<i>Натисни на посилання щоб скопіювати</i>",
        "be": "🔗 Твая рэферальная спасылка:\n\n<code>{link}</code>\n\n<i>Націсні на спасылку каб скапіяваць</i>",
        "kk": "🔗 Сіздің рефералдық сілтемеңіз:\n\n<code>{link}</code>\n\n<i>Көшіру үшін сілтемені басыңыз</i>",
        "ro": "🔗 Linkul tău de recomandare:\n\n<code>{link}</code>\n\n<i>Apasă pe link pentru a copia</i>",
        "uz": "🔗 Sizning referal havolangiz:\n\n<code>{link}</code>\n\n<i>Nusxalash uchun havolani bosing</i>",
    },

    # ── Push notifications (scheduler) ────────────────────────────────────────
    "push_due": {
        "ru": "🃏 <b>Время повторить слова!</b>\n\nК повторению готово: <b>{n}</b>\nЗайди в 📚 Словарь → Повторять сейчас.",
        "uk": "🃏 <b>Час повторити слова!</b>\n\nДо повторення готово: <b>{n}</b>\nЗайди в 📚 Словник → Повторювати зараз.",
        "be": "🃏 <b>Час паўтарыць словы!</b>\n\nДа паўтарэння гатова: <b>{n}</b>\nЗайдзі ў 📚 Слоўнік → Паўтараць зараз.",
        "kk": "🃏 <b>Сөздерді қайталау уақыты!</b>\n\nҚайталауға дайын: <b>{n}</b>\n📚 Сөздік → Қазір қайталау бөліміне кіріңіз.",
        "ro": "🃏 <b>E timpul să repeți cuvintele!</b>\n\nPregătite pentru repetare: <b>{n}</b>\nIntră în 📚 Vocabular → Repetă acum.",
        "uz": "🃏 <b>So'zlarni takrorlash vaqti!</b>\n\nTakrorlashga tayyor: <b>{n}</b>\n📚 Lug'at → Hozir takrorlash bo'limiga kiring.",
    },
    "push_streak": {
        "ru": "🔥 <b>Не потеряй стрик!</b>\n\nТвоя серия: <b>{n} дн.</b> — не прерывай её.\nНапиши пару фраз в 💬 Чат или повтори слова — этого достаточно.",
        "uk": "🔥 <b>Не втрать стрік!</b>\n\nТвоя серія: <b>{n} дн.</b> — не переривай її.\nНапиши пару фраз у 💬 Чат або повтори слова — цього достатньо.",
        "be": "🔥 <b>Не страць стрык!</b>\n\nТвая серыя: <b>{n} дн.</b> — не перарывай яе.\nНапішы пару фраз у 💬 Чат або паўтары словы — гэтага дастаткова.",
        "kk": "🔥 <b>Стрикті жоғалтпа!</b>\n\nСіздің серияңыз: <b>{n} күн</b> — үзбеңіз.\n💬 Чатқа бірнеше сөйлем жазыңыз немесе сөздерді қайталаңыз — жеткілікті.",
        "ro": "🔥 <b>Nu pierde streak-ul!</b>\n\nSeria ta: <b>{n} zile</b> — nu o întrerupe.\nScrie câteva fraze în 💬 Chat sau repetă cuvintele — e suficient.",
        "uz": "🔥 <b>Strikni yo'qotma!</b>\n\nSizning seriyangiz: <b>{n} kun</b> — uzmang.\n💬 Chatga bir-ikki ibora yozing yoki so'zlarni takrorlang — shu yetarli.",
    },
    "push_expiry": {
        "ru": "⏰ <b>Подписка {plan} заканчивается через 3 дня</b>\n\nСрок: {date}\n\nПродли в разделе 💎 Тарифы чтобы не потерять безлимитный доступ.",
        "uk": "⏰ <b>Підписка {plan} закінчується через 3 дні</b>\n\nТермін: {date}\n\nПродовж у розділі 💎 Тарифи щоб не втратити безлімітний доступ.",
        "be": "⏰ <b>Падпіска {plan} заканчваецца праз 3 дні</b>\n\nТэрмін: {date}\n\nПрацягні ў раздзеле 💎 Тарыфы каб не страціць безлімітны доступ.",
        "kk": "⏰ <b>{plan} жазылымы 3 күннен кейін аяқталады</b>\n\nМерзімі: {date}\n\nШексіз қолжетімділікті жоғалтпау үшін 💎 Тарифтер бөлімінде ұзартыңыз.",
        "ro": "⏰ <b>Abonamentul {plan} expiră în 3 zile</b>\n\nTermen: {date}\n\nPrelungește în secțiunea 💎 Planuri ca să nu pierzi accesul nelimitat.",
        "uz": "⏰ <b>{plan} obunasi 3 kundan keyin tugaydi</b>\n\nMuddati: {date}\n\nCheksiz kirishni yo'qotmaslik uchun 💎 Tariflar bo'limida uzaytiring.",
    },
    "push_weekly": {
        "ru": "📊 <b>Итоги недели</b>\n\n💬 Сообщений: <b>{msgs}</b>\n📅 Активных дней: <b>{days}</b>\n{streak_line}🎓 Уровень: <b>{level}</b>   ·   XP: <b>{xp}</b>\n{weak_line}\nПродолжай в том же духе — до следующей недели! 💪",
        "uk": "📊 <b>Підсумки тижня</b>\n\n💬 Повідомлень: <b>{msgs}</b>\n📅 Активних днів: <b>{days}</b>\n{streak_line}🎓 Рівень: <b>{level}</b>   ·   XP: <b>{xp}</b>\n{weak_line}\nПродовжуй у тому ж дусі — до наступного тижня! 💪",
        "be": "📊 <b>Вынікі тыдня</b>\n\n💬 Паведамленняў: <b>{msgs}</b>\n📅 Актыўных дзён: <b>{days}</b>\n{streak_line}🎓 Узровень: <b>{level}</b>   ·   XP: <b>{xp}</b>\n{weak_line}\nПрацягвай у тым жа духу — да наступнага тыдня! 💪",
        "kk": "📊 <b>Апта қорытындысы</b>\n\n💬 Хабарламалар: <b>{msgs}</b>\n📅 Белсенді күндер: <b>{days}</b>\n{streak_line}🎓 Деңгей: <b>{level}</b>   ·   XP: <b>{xp}</b>\n{weak_line}\nОсылай жалғастырыңыз — келесі аптаға дейін! 💪",
        "ro": "📊 <b>Rezumatul săptămânii</b>\n\n💬 Mesaje: <b>{msgs}</b>\n📅 Zile active: <b>{days}</b>\n{streak_line}🎓 Nivel: <b>{level}</b>   ·   XP: <b>{xp}</b>\n{weak_line}\nContinuă tot așa — pe săptămâna viitoare! 💪",
        "uz": "📊 <b>Hafta yakunlari</b>\n\n💬 Xabarlar: <b>{msgs}</b>\n📅 Faol kunlar: <b>{days}</b>\n{streak_line}🎓 Daraja: <b>{level}</b>   ·   XP: <b>{xp}</b>\n{weak_line}\nShu ruhda davom eting — keyingi haftagacha! 💪",
    },
    "push_weekly_streak": {
        "ru": "🔥 Стрик: <b>{n} дн.</b>\n", "uk": "🔥 Стрік: <b>{n} дн.</b>\n", "be": "🔥 Стрык: <b>{n} дн.</b>\n",
        "kk": "🔥 Стрик: <b>{n} күн</b>\n", "ro": "🔥 Streak: <b>{n} zile</b>\n", "uz": "🔥 Strik: <b>{n} kun</b>\n",
    },
    "push_weekly_weak": {
        "ru": "📌 Работаем над: <i>{topics}</i>\n", "uk": "📌 Працюємо над: <i>{topics}</i>\n", "be": "📌 Працуем над: <i>{topics}</i>\n",
        "kk": "📌 Жұмыс істеп жатырмыз: <i>{topics}</i>\n", "ro": "📌 Lucrăm la: <i>{topics}</i>\n", "uz": "📌 Ustida ishlayapmiz: <i>{topics}</i>\n",
    },
    "push_checkin": {
        "ru": "🌅 <b>Время для Daily Check-in!</b>\n\nТема: <b>{topic}</b>{streak_line}\n\nЗайди в 👤 Профиль → 🌅 Daily Check-in и ответь на 3 вопроса.",
        "uk": "🌅 <b>Час для Daily Check-in!</b>\n\nТема: <b>{topic}</b>{streak_line}\n\nЗайди в 👤 Профіль → 🌅 Daily Check-in і дай відповідь на 3 питання.",
        "be": "🌅 <b>Час для Daily Check-in!</b>\n\nТэма: <b>{topic}</b>{streak_line}\n\nЗайдзі ў 👤 Профіль → 🌅 Daily Check-in і адкажы на 3 пытанні.",
        "kk": "🌅 <b>Daily Check-in уақыты!</b>\n\nТақырып: <b>{topic}</b>{streak_line}\n\n👤 Профиль → 🌅 Daily Check-in бөліміне кіріп, 3 сұраққа жауап беріңіз.",
        "ro": "🌅 <b>E timpul pentru Daily Check-in!</b>\n\nTema: <b>{topic}</b>{streak_line}\n\nIntră în 👤 Profil → 🌅 Daily Check-in și răspunde la 3 întrebări.",
        "uz": "🌅 <b>Daily Check-in vaqti!</b>\n\nMavzu: <b>{topic}</b>{streak_line}\n\n👤 Profil → 🌅 Daily Check-in bo'limiga kirib, 3 savolga javob bering.",
    },
    "push_checkin_streak": {
        "ru": "\n🔥 Стрик: {n} дн.", "uk": "\n🔥 Стрік: {n} дн.", "be": "\n🔥 Стрык: {n} дн.",
        "kk": "\n🔥 Стрик: {n} күн", "ro": "\n🔥 Streak: {n} zile", "uz": "\n🔥 Strik: {n} kun",
    },
    "push_upsell": {
        "ru": "💎 <b>Открой полный EngSpeech</b>\n\nНа бесплатном плане доступно только 5 сообщений в день.\n\n⚡ <b>Pro</b> — безлимит · GPT-5.4-nano · голосовые · оценка произношения · Shadowing Mode\n\nОт <b>250 ₽/мес</b> — попробуй сегодня 👇\n\n/start → 💎 Тарифы",
        "uk": "💎 <b>Відкрий повний EngSpeech</b>\n\nНа безкоштовному плані доступно лише 5 повідомлень на день.\n\n⚡ <b>Pro</b> — безліміт · GPT-5.4-nano · голосові · оцінка вимови · Shadowing Mode\n\nВід <b>250 ₽/міс</b> — спробуй сьогодні 👇\n\n/start → 💎 Тарифи",
        "be": "💎 <b>Адкрый поўны EngSpeech</b>\n\nНа бясплатным плане даступна толькі 5 паведамленняў у дзень.\n\n⚡ <b>Pro</b> — безліміт · GPT-5.4-nano · галасавыя · ацэнка вымаўлення · Shadowing Mode\n\nАд <b>250 ₽/мес</b> — паспрабуй сёння 👇\n\n/start → 💎 Тарыфы",
        "kk": "💎 <b>Толық EngSpeech-ті ашыңыз</b>\n\nТегін жоспарда күніне тек 5 хабарлама қолжетімді.\n\n⚡ <b>Pro</b> — шексіз · GPT-5.4-nano · дауыстық · айтылымды бағалау · Shadowing Mode\n\n<b>250 ₽/ай</b> бастап — бүгін байқап көріңіз 👇\n\n/start → 💎 Тарифтер",
        "ro": "💎 <b>Deblochează EngSpeech complet</b>\n\nPe planul gratuit sunt disponibile doar 5 mesaje pe zi.\n\n⚡ <b>Pro</b> — nelimitat · GPT-5.4-nano · mesaje vocale · evaluarea pronunției · Shadowing Mode\n\nDe la <b>250 ₽/lună</b> — încearcă azi 👇\n\n/start → 💎 Planuri",
        "uz": "💎 <b>To'liq EngSpeech-ni oching</b>\n\nBepul rejada kuniga atigi 5 ta xabar mavjud.\n\n⚡ <b>Pro</b> — cheksiz · GPT-5.4-nano · ovozli · talaffuz bahosi · Shadowing Mode\n\n<b>250 ₽/oy</b> dan — bugun sinab ko'ring 👇\n\n/start → 💎 Tariflar",
    },
    "push_review": {
        "ru": "⭐ <b>Оставь отзыв — получи +1 день Pro!</b>\n\nТвоё мнение очень важно для нас.\n\nНапиши в @EngSpeech_support_bot честный отзыв о боте и мы сразу добавим тебе <b>1 бесплатный день Pro</b>.\n\n<i>Не чаще одного раза в 7 дней.</i>",
        "uk": "⭐ <b>Залиш відгук — отримай +1 день Pro!</b>\n\nТвоя думка дуже важлива для нас.\n\nНапиши в @EngSpeech_support_bot чесний відгук про бота і ми одразу додамо тобі <b>1 безкоштовний день Pro</b>.\n\n<i>Не частіше одного разу на 7 днів.</i>",
        "be": "⭐ <b>Пакінь водгук — атрымай +1 дзень Pro!</b>\n\nТваё меркаванне вельмі важнае для нас.\n\nНапішы ў @EngSpeech_support_bot шчыры водгук пра бота і мы адразу дадамо табе <b>1 бясплатны дзень Pro</b>.\n\n<i>Не часцей аднаго разу ў 7 дзён.</i>",
        "kk": "⭐ <b>Пікір қалдырыңыз — +1 күн Pro алыңыз!</b>\n\nСіздің пікіріңіз біз үшін өте маңызды.\n\n@EngSpeech_support_bot-қа бот туралы шынайы пікір жазыңыз, біз бірден <b>1 тегін Pro күнін</b> қосамыз.\n\n<i>7 күнде бір реттен жиі емес.</i>",
        "ro": "⭐ <b>Lasă un review — primește +1 zi Pro!</b>\n\nPărerea ta e foarte importantă pentru noi.\n\nScrie la @EngSpeech_support_bot un review sincer despre bot și îți adăugăm imediat <b>1 zi gratuită de Pro</b>.\n\n<i>Nu mai des de o dată la 7 zile.</i>",
        "uz": "⭐ <b>Fikr qoldiring — +1 kun Pro oling!</b>\n\nSizning fikringiz biz uchun juda muhim.\n\n@EngSpeech_support_bot-ga bot haqida halol fikr yozing va biz darhol sizga <b>1 bepul Pro kunini</b> qo'shamiz.\n\n<i>7 kunda bir martadan ko'p emas.</i>",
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
    if native_lang == "kk":
        return "in Kazakh using Cyrillic script only (never use Latin Kazakh alphabet)"
    full = LANG_FULL.get(native_lang, "Russian")
    return f"in {full}"
