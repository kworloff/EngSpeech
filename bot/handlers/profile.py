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
from db.models import SubscriptionPlan, User
from services.vocab_service import get_word_count

router = Router()

BOT_USERNAME = "engspeech_bot"

PLAN_LABELS = {
    SubscriptionPlan.FREE: "🆓 Free",
    SubscriptionPlan.BASIC: "⭐ Basic",
    SubscriptionPlan.PRO: "🚀 Pro",
    SubscriptionPlan.PREMIUM: "💎 Premium",
}


def _profile_kb(ref_link: str, is_admin: bool = False, is_premium: bool = False, notify_on: bool = True) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(
            text="🔗 Поделиться ссылкой",
            switch_inline_query=ref_link,
            style="primary",
        )],
        [InlineKeyboardButton(
            text="📋 Скопировать",
            switch_inline_query_current_chat=ref_link,
        )],
        [InlineKeyboardButton(
            text="🪙 Купить токены",
            callback_data="tokens:menu",
        )],
        [InlineKeyboardButton(
            text="🔔 Уведомления: вкл" if notify_on else "🔕 Уведомления: выкл",
            callback_data="profile:notify:toggle",
        )],
    ]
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
            text="💎 Оформить подписку",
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

    text = (
        f"👤 <b>{user.first_name}</b>\n\n"

        f"{status_block}\n\n"

        f"📊 <b>Прогресс</b>\n"
        f"Уровень: <b>{user.level}</b>\n"
        f"XP: <b>{user.xp}</b>   ·   Стрик: <b>{user.streak} дн.</b>\n"
        f"Слов в словаре: <b>{word_count}</b>\n"
        f"🪙 Токены: <b>{user.tokens}</b>\n\n"

        f"🎁 <b>Реферальная программа</b>\n"
        f"Приглашено: <b>{invited_total}</b>   ·   Активных: <b>{invited_active}</b>\n"
        f"<i>Активный — друг, оформивший платную подписку.\n"
        f"За каждого активного: +7 дней твоего текущего плана.</i>\n\n"
        f"Твоя ссылка:\n<code>{ref_link}</code>"
    )
    return text, ref_link


@router.message(F.text == "👤 Профиль")
async def menu_profile(message: Message, user: User, session: AsyncSession) -> None:
    text, ref_link = await _profile_text(user, session)
    is_premium = user.subscription == SubscriptionPlan.PREMIUM
    notify_on = (user.memory or {}).get("notify_enabled", True)
    await message.answer(
        text,
        reply_markup=_profile_kb(ref_link, is_admin=user.id == ADMIN_ID, is_premium=is_premium, notify_on=notify_on),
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
    try:
        await call.message.edit_reply_markup(
            reply_markup=_profile_kb(
                ref_link,
                is_admin=user.id == ADMIN_ID,
                is_premium=is_premium,
                notify_on=mem["notify_enabled"],
            )
        )
    except Exception:
        pass
    status = "включены 🔔" if mem["notify_enabled"] else "выключены 🔕"
    await call.answer(f"Уведомления {status}", show_alert=True)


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
        "⭐ <b>Basic · 299 ₽ / мес</b>\n"
        "   200 сообщений + 50 голосовых в день\n\n"
        "🚀 <b>Pro · 499 ₽ / мес</b>\n"
        "   Безлимит · GPT-5.4-nano · Персональная память\n\n"
        "💎 <b>Premium · 999 ₽ / мес</b>\n"
        "   Всё из Pro + Аналитика + Приоритетный ответ\n\n"
        "<i>Принимаем Telegram Stars и криптовалюту</i>",
        reply_markup=upgrade_inline(),
    )
