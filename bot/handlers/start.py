from datetime import datetime, timezone

from aiogram import F, Router
from aiogram.filters import CommandObject, CommandStart
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton, Message
from sqlalchemy.ext.asyncio import AsyncSession

from bot.keyboards.main_kb import info_kb, learn_menu_kb, main_menu, miniapp_btn, onboarding_start, practice_menu_kb, upgrade_inline, upsell_nudge_kb
from bot.texts.strings import LANGS, TG_LANG_MAP, all_variants, t
from db.models import CefrLevel, User
from services.funnel_service import log_event
from services.xp_service import get_progress, progress_bar


def lang_select_kb(highlight: str | None = None) -> InlineKeyboardMarkup:
    """Inline keyboard for language selection."""
    items = list(LANGS.items())
    rows = []
    row = []
    for code, label in items:
        text = f"✓ {label}" if code == highlight else label
        row.append(InlineKeyboardButton(text=text, callback_data=f"set_lang:{code}"))
        if len(row) == 2:
            rows.append(row)
            row = []
    if row:
        rows.append(row)
    return InlineKeyboardMarkup(inline_keyboard=rows)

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

    # Метка источника трафика: сохраняем один раз, при первом визите
    if command.args and user.acquisition_source is None and not command.args.startswith(("duel_", "ref_")):
        user.acquisition_source = command.args[:64]
        await session.commit()

    await log_event(session, user.id, "start")
    await session.commit()

    if user.level == CefrLevel.UNKNOWN:
        # Автодетект языка по Telegram language_code
        tg_lang = (message.from_user.language_code or "").lower()[:2]
        suggested = TG_LANG_MAP.get(tg_lang)  # None если русский или неизвестный

        # Показываем выбор языка только новым пользователям у которых native_lang ещё не выбран вручную
        if not user.native_lang or user.native_lang == "ru":
            if suggested:
                # Для нерусских — сразу предлагаем их язык первым
                user.native_lang = suggested
                await session.commit()

        lang = user.native_lang or "ru"
        await message.answer(
            t(lang, "choose_lang"),
            reply_markup=lang_select_kb(highlight=lang),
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
            reply_markup=main_menu(user.native_lang or "ru"),
        )
        await message.answer(
            "📱 Или открой полноценное приложение:",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[[miniapp_btn()]]),
        )


# ── Language selection callback ───────────────────────────────────────────────

@router.callback_query(F.data.startswith("set_lang:"))
async def cb_set_lang(call: CallbackQuery, user: User, session: AsyncSession) -> None:
    code = call.data.split(":")[1]
    _supported = {"ru", "uk", "be", "kk", "ro", "uz"}
    if code not in _supported:
        await call.answer()
        return

    user.native_lang = code
    await session.commit()

    lang = code
    await call.answer(t(lang, "lang_saved"))

    if user.level == CefrLevel.UNKNOWN:
        # Продолжаем онбординг — показываем приветствие и кнопку начала теста
        await call.message.edit_text(
            t(lang, "welcome"),
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(
                    text="🚀 Пройти тест уровня" if lang == "ru" else "🚀 Start level test",
                    callback_data="onboarding_start"
                )]
            ]),
        )
    else:
        # Смена языка из профиля — обновляем инлайн и сразу отправляем новую reply-клавиатуру
        try:
            await call.message.edit_reply_markup(reply_markup=lang_select_kb(highlight=code))
        except Exception:
            pass
        await call.message.answer(
            t(lang, "lang_saved"),
            reply_markup=main_menu(lang),
        )


@router.callback_query(F.data == "onboarding_start")
async def cb_onboarding_start(call: CallbackQuery, user: User, session: AsyncSession) -> None:
    await call.message.delete()
    await call.message.answer(
        "Для начала пройдём короткую калибровку уровня:",
        reply_markup=onboarding_start(),
    )


# ── Menu button handlers ───────────────────────────────────────────────────────

@router.message(F.text.in_(all_variants("menu_chat")))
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




@router.message(F.text.in_(all_variants("menu_learn")))
async def menu_learn(message: Message, user: User) -> None:
    if user.level == CefrLevel.UNKNOWN:
        await message.answer("Сначала определи уровень — нажми /start")
        return
    await message.answer(
        "🎯 <b>Учиться</b>\n\n"
        "Курсы, ежедневные задания и практика с преподавателем.",
        reply_markup=learn_menu_kb(),
    )


@router.message(F.text.in_(all_variants("menu_practice")))
async def menu_practice(message: Message, user: User) -> None:
    if user.level == CefrLevel.UNKNOWN:
        await message.answer("Сначала определи уровень — нажми /start")
        return
    await message.answer(
        "🎭 <b>Практика</b>\n\n"
        "Ролевые сценарии и shadowing для разговорного английского.",
        reply_markup=practice_menu_kb(),
    )


@router.callback_query(F.data == "practice:scenarios")
async def cb_practice_scenarios(call: CallbackQuery) -> None:
    from bot.handlers.scenarios import _scenarios_kb
    await call.answer()
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except Exception:
        pass
    await call.message.answer(
        "🎭 <b>Ролевые сценарии</b>\n\n"
        "Выбери ситуацию — я войду в роль и мы проведём реальный диалог на английском.\n"
        "Обратная связь и XP работают как в обычном чате.\n\n"
        "Чтобы выйти из сценария — нажми <b>🆕 Новый диалог</b>.",
        reply_markup=_scenarios_kb(),
    )


# Legacy-кнопки старых reply-клавиатур (до рефакторинга меню 12.5)
@router.message(F.text.in_({"📅 Задания", "🎯 Уроки", "🌍 Реальный English"}))
async def menu_legacy_learn(message: Message, user: User) -> None:
    await message.answer(
        "Меню обновилось! Учебные разделы теперь здесь 👇",
        reply_markup=main_menu(user.native_lang or "ru"),
    )
    await message.answer("🎯 <b>Учиться</b>", reply_markup=learn_menu_kb())


@router.message(F.text == "🎭 Сценарии")
async def menu_legacy_practice(message: Message, user: User) -> None:
    await message.answer(
        "Меню обновилось! Практика теперь здесь 👇",
        reply_markup=main_menu(),
    )
    await message.answer("🎭 <b>Практика</b>", reply_markup=practice_menu_kb())


@router.message(F.text.in_(all_variants("menu_help")))
async def menu_info(message: Message) -> None:
    await message.answer(
        "ℹ️ <b>Информация</b>\n\n"
        "Документы, поддержка и гайд по боту.",
        reply_markup=info_kb(),
    )


_PAYWALL_TEXT = (
    "💎 <b>Тарифы EngSpeech</b>\n\n"
    "🚀 <b>Рекомендуем — Pro · 250 ₽ / мес</b>\n"
    "Безлимит диалогов и голоса · GPT-5.4-nano · Личная память о твоём прогрессе\n"
    "или <b>1990 ₽ / год</b> — на 33% дешевле помесячной оплаты\n\n"
    "<b>EngSpeech Pro vs Duolingo Super</b>\n"
    "✅ Живой AI-диалог — у Duolingo нет\n"
    "✅ Голосовая практика — у Duolingo нет\n"
    "✅ Разбор ошибок — у Duolingo нет\n"
    "✅ 250 ₽/мес — Duolingo берёт 750 ₽\n\n"
    "<i>Другие варианты: ⭐ Basic — 99 ₽/мес (160 текст. + 40 голос. в день) · 💎 Premium — 499 ₽/мес (Pro + аналитика, экзамены, личный план)</i>\n\n"
    "🔒 Без автосписаний — платишь один раз за выбранный период. Мы напомним за 3 дня до конца, а по истечении лимиты просто вернутся к бесплатным — без сюрпризов на карте.\n"
    "<i>СБП · Telegram Stars · Криптовалюта</i>"
)


def _plan_status_line(user: User) -> str:
    plan_labels = {
        "free": "🆓 Бесплатный",
        "basic": "⭐ Basic",
        "pro": "🚀 Pro",
        "premium": "💎 Premium",
    }
    current_label = plan_labels.get(user.subscription, user.subscription)
    if user.subscription == "free" or not user.subscription_until:
        return f"Твой план: <b>{current_label}</b>\n\n"

    now = datetime.now(timezone.utc)
    until = user.subscription_until
    if until.tzinfo is None:
        until = until.replace(tzinfo=timezone.utc)
    days_left = (until - now).days

    if days_left <= 3:
        # Совпадает с окном subscription_expiry_loop — не даём противоречивых сроков
        n = max(days_left, 0)
        return (
            f"Твой план: <b>{current_label}</b>\n"
            f"⏳ Осталось <b>{n} {'день' if n == 1 else 'дня' if 1 < n < 5 else 'дней'}</b> — "
            f"продли сейчас, чтобы не потерять безлимит и не начинать заново.\n\n"
        )
    return f"Твой план: <b>{current_label}</b> · действует до {until.strftime('%d.%m.%Y')}\n\n"


@router.message(F.text.in_(all_variants("menu_plans")))
async def menu_premium(message: Message, user: User, session: AsyncSession) -> None:
    await log_event(session, user.id, "paywall_seen")
    await session.commit()
    await message.answer(
        _plan_status_line(user) + _PAYWALL_TEXT,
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
    await call.message.answer(_plan_status_line(user) + _PAYWALL_TEXT, reply_markup=upgrade_inline())


@router.callback_query(F.data == "upsell:dismiss")
async def cb_upsell_dismiss(call: CallbackQuery) -> None:
    try:
        await call.answer()
        await call.message.delete()
    except Exception:
        pass
