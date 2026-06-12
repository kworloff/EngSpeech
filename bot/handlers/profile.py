from datetime import datetime, timezone

from aiogram import F, Router
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from bot.filters.admin import ADMIN_ID
from bot.texts.strings import all_variants, t
from db.models import SubscriptionPlan, User
from services.vocab_service import get_word_count
from services.xp_service import get_progress, progress_bar

_LEVEL_DESCRIPTIONS = {
    "A1": "Начинающий", "A2": "Базовый", "B1": "Средний",
    "B2": "Выше среднего", "C1": "Продвинутый", "C2": "Мастер",
}
_LEVEL_PATH = {
    "A1": "🔵 A1  ·  A2  ·  B1  ·  B2  ·  C1  ·  C2",
    "A2": "✅ A1  ·  🔵 A2  ·  B1  ·  B2  ·  C1  ·  C2",
    "B1": "✅ A1  ·  ✅ A2  ·  🔵 B1  ·  B2  ·  C1  ·  C2",
    "B2": "✅ A1  ·  ✅ A2  ·  ✅ B1  ·  🔵 B2  ·  C1  ·  C2",
    "C1": "✅ A1  ·  ✅ A2  ·  ✅ B1  ·  ✅ B2  ·  🔵 C1  ·  C2",
    "C2": "✅ A1  ·  ✅ A2  ·  ✅ B1  ·  ✅ B2  ·  ✅ C1  ·  🔵 C2",
}

router = Router()

BOT_USERNAME = "engspeech_bot"

PLAN_LABELS = {
    SubscriptionPlan.FREE: "🆓 Free",
    SubscriptionPlan.BASIC: "⭐ Basic",
    SubscriptionPlan.PRO: "🚀 Pro",
    SubscriptionPlan.PREMIUM: "💎 Premium",
}


def _profile_kb(ref_link: str, is_admin: bool = False, is_premium: bool = False, notify_on: bool = True, has_level: bool = True, is_paid: bool = False, lang: str = "ru") -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(
            text=t(lang, "pf_share"),
            switch_inline_query=ref_link,
            style="primary",
        )],
        [InlineKeyboardButton(
            text=t(lang, "pf_copy"),
            callback_data="profile:copy_ref",
        )],
        [InlineKeyboardButton(
            text=t(lang, "pf_tokens"),
            callback_data="tokens:menu",
        )],
        [InlineKeyboardButton(
            text=t(lang, "pf_gift"),
            callback_data="gift:menu",
        )],
        [InlineKeyboardButton(
            text=t(lang, "pf_notify_on") if notify_on else t(lang, "pf_notify_off"),
            callback_data="profile:notify:toggle",
        )],
        [InlineKeyboardButton(
            text=t(lang, "btn_change_lang"),
            callback_data="profile:lang",
        )],
    ]
    if is_paid or is_admin:
        rows.append([InlineKeyboardButton(
            text="🌅 Daily Check-in",
            callback_data="checkin:menu",
        )])
        rows.append([InlineKeyboardButton(
            text="🎙 Shadowing Mode",
            callback_data="shadow:menu",
        )])
    if has_level:
        rows.append([InlineKeyboardButton(
            text=t(lang, "pf_story"),
            callback_data="story:menu",
        )])
    if is_admin or is_premium:
        rows.append([InlineKeyboardButton(
            text="📈 Аналитика",
            callback_data="analytics:show",
            style="primary",
        )])
    if is_admin:
        rows.append([InlineKeyboardButton(
            text="🛡 Админ-панель",
            callback_data="profile:admin",
            style="danger",
        )])
    elif not is_premium:
        rows.append([InlineKeyboardButton(
            text=t(lang, "pf_subscribe"),
            callback_data="profile:plans",
            style="success",
        )])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def _format_subscription(user: User) -> str:
    plan = PLAN_LABELS.get(user.subscription, user.subscription)

    if user.subscription == SubscriptionPlan.FREE:
        return f"План: <b>{plan}</b>\n<i>Без срока — базовые функции</i>"

    until = user.subscription_until
    if until is None:
        return f"План: <b>{plan}</b>\n<i>Срок не задан</i>"

    if until.tzinfo is None:
        until = until.replace(tzinfo=timezone.utc)
    now = datetime.now(timezone.utc)
    days_left = (until - now).days

    if days_left < 0:
        return (
            f"План: <b>{plan}</b>\n"
            f"⚠️ Истёк {until.strftime('%d.%m.%Y')} — продли в разделе Тарифы"
        )

    return (
        f"План: <b>{plan}</b>\n"
        f"Действует до: <b>{until.strftime('%d.%m.%Y')}</b>\n"
        f"Осталось: <b>{days_left} дн.</b>"
    )


async def _profile_text(user: User, session: AsyncSession) -> tuple[str, str]:
    """Возвращает (текст профиля, реф-ссылка)."""
    # Реф-статистика
    invited_total = await session.scalar(
        select(func.count(User.id)).where(User.referred_by == user.id)
    ) or 0
    invited_active = await session.scalar(
        select(func.count(User.id)).where(
            User.referred_by == user.id,
            User.subscription != SubscriptionPlan.FREE,
            User.subscription_via_promo.is_(False),
        )
    ) or 0
    ref_link = f"https://t.me/{BOT_USERNAME}?start=ref_{user.id}"

    # Словарь
    word_count = await get_word_count(session, user.id)

    is_admin = user.id == ADMIN_ID

    if is_admin:
        status_block = (
            "🛡 <b>Статус</b>\n"
            "<b>Администратор</b> — безлимитный доступ ко всем функциям\n"
            "<i>Команда /admin для панели управления</i>"
        )
    else:
        status_block = f"💎 <b>Подписка</b>\n{_format_subscription(user)}"

    # Progress block
    prog = get_progress(user)
    level_title = _LEVEL_DESCRIPTIONS.get(user.level, "")
    level_path = _LEVEL_PATH.get(user.level, "")
    if prog["is_max"]:
        progress_line = "🏆 Максимальный уровень C2"
    else:
        bar = progress_bar(prog["percent"])
        progress_line = f"{bar} {prog['percent']}%  →  {prog['next']}  ({prog['in_level']}/{prog['needed']} XP)"

    text = (
        f"👤 <b>{user.first_name}</b>\n\n"

        f"{status_block}\n\n"

        f"📊 <b>Прогресс</b>\n"
        f"<b>{user.level}</b> · {level_title}\n"
        f"{level_path}\n"
        f"{progress_line}\n\n"
        f"⚡ XP: <b>{user.xp}</b>   ·   🔥 Стрик: <b>{user.streak} дн.</b>   ·   💬 Сегодня: <b>{user.messages_today}</b>\n"
        f"📚 Слов: <b>{word_count}</b>   ·   🪙 Токены: <b>{user.tokens}</b>\n\n"

        f"🎁 <b>Реферальная программа</b>\n"
        f"Приглашено: <b>{invited_total}</b>   ·   Активных: <b>{invited_active}</b>\n"
        f"<i>За каждого активного: +7 дней твоего текущего плана.</i>\n\n"
        f"Твоя ссылка:\n<code>{ref_link}</code>"
    )
    return text, ref_link


@router.message(F.text.in_(all_variants("menu_profile")))
async def menu_profile(message: Message, user: User, session: AsyncSession) -> None:
    text, ref_link = await _profile_text(user, session)
    is_premium = user.subscription == SubscriptionPlan.PREMIUM
    is_paid = user.subscription != SubscriptionPlan.FREE
    notify_on = (user.memory or {}).get("notify_enabled", True)
    has_level = user.level not in (None, "unknown")
    await message.answer(
        text,
        reply_markup=_profile_kb(ref_link, is_admin=user.id == ADMIN_ID, is_premium=is_premium, notify_on=notify_on, has_level=has_level, is_paid=is_paid, lang=user.native_lang or "ru"),
        disable_web_page_preview=True,
    )


@router.callback_query(F.data == "profile:copy_ref")
async def cb_copy_ref(call: CallbackQuery, user: User) -> None:
    await call.answer()
    ref_link = f"https://t.me/{BOT_USERNAME}?start=ref_{user.id}"
    await call.message.answer(
        t(user.native_lang or "ru", "copy_ref").format(link=ref_link),
        disable_web_page_preview=True,
    )


@router.callback_query(F.data == "profile:notify:toggle")
async def cb_notify_toggle(call: CallbackQuery, user: User, session: AsyncSession) -> None:
    await call.answer()
    mem = dict(user.memory or {})
    current = mem.get("notify_enabled", True)
    mem["notify_enabled"] = not current
    user.memory = mem
    await session.commit()

    _, ref_link = await _profile_text(user, session)
    is_premium = user.subscription == SubscriptionPlan.PREMIUM
    is_paid = user.subscription != SubscriptionPlan.FREE
    has_level = user.level not in (None, "unknown")
    lang = user.native_lang or "ru"
    try:
        await call.message.edit_reply_markup(
            reply_markup=_profile_kb(
                ref_link,
                is_admin=user.id == ADMIN_ID,
                is_premium=is_premium,
                notify_on=mem["notify_enabled"],
                has_level=has_level,
                is_paid=is_paid,
                lang=lang,
            )
        )
    except Exception:
        pass
    await call.answer(t(lang, "notify_alert_on" if mem["notify_enabled"] else "notify_alert_off"), show_alert=True)


@router.callback_query(F.data == "profile:lang")
async def cb_profile_lang(call: CallbackQuery, user: User) -> None:
    from bot.handlers.start import lang_select_kb
    lang = user.native_lang or "ru"
    await call.message.answer(
        t(lang, "choose_lang"),
        reply_markup=lang_select_kb(highlight=lang),
    )
    await call.answer()


@router.callback_query(F.data == "profile:admin")
async def cb_admin_panel(call: CallbackQuery) -> None:
    try:
        await call.answer()
    except Exception:
        pass
    await call.message.answer("Открываю админ-панель — команда /admin")


@router.callback_query(F.data == "profile:plans")
async def cb_plans(call: CallbackQuery) -> None:
    try:
        await call.answer()
    except Exception:
        pass
    from bot.keyboards.main_kb import upgrade_inline
    await call.message.answer(
        "💎 <b>Тарифы EngSpeech</b>\n\n"
        "⭐ <b>Basic · 150 ₽ / мес</b>\n"
        "   160 сообщений + 40 голосовых в день\n\n"
        "🚀 <b>Pro · 250 ₽ / мес</b>\n"
        "   Безлимит · GPT-5.4-nano · Персональная память\n\n"
        "💎 <b>Premium · 499 ₽ / мес</b>\n"
        "   Всё из Pro + Аналитика + Приоритетный ответ\n\n"
        "<i>Принимаем Telegram Stars и криптовалюту</i>",
        reply_markup=upgrade_inline(),
    )
