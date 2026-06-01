import random
import string
from datetime import datetime, timedelta, timezone

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    LabeledPrice,
    Message,
)
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from db.models import GiftCode, SubscriptionPlan, User
from db.session import async_session_maker

router = Router()

GIFT_PLANS = {
    "basic": {"label": "⭐ Basic — 30 дней", "stars": 150, "plan": SubscriptionPlan.BASIC, "days": 30},
    "pro":   {"label": "🚀 Pro — 30 дней",   "stars": 250, "plan": SubscriptionPlan.PRO,   "days": 30},
    "premium": {"label": "💎 Premium — 30 дней", "stars": 500, "plan": SubscriptionPlan.PREMIUM, "days": 30},
}

GIFTER_BONUS_DAYS = 3


def _gift_plans_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="⭐ Basic — 150 ★", callback_data="gift:buy:basic")],
        [InlineKeyboardButton(text="🚀 Pro — 250 ★",   callback_data="gift:buy:pro")],
        [InlineKeyboardButton(text="💎 Premium — 500 ★", callback_data="gift:buy:premium")],
    ])


def _gen_code() -> str:
    return "".join(random.choices(string.ascii_uppercase + string.digits, k=10))


# ── Show gift menu ─────────────────────────────────────────────────────────────

@router.callback_query(F.data == "gift:menu")
async def cb_gift_menu(call: CallbackQuery) -> None:
    await call.answer()
    await call.message.answer(
        "🎁 <b>Подарить подписку другу</b>\n\n"
        "Выбери тариф — сгенерируем уникальный код.\n"
        "Отправь его другу, он активирует через /gift КОД.\n\n"
        "⭐ Basic — 150 ★ (~299 ₽) · 30 дней\n"
        "🚀 Pro — 250 ★ (~499 ₽) · 30 дней\n"
        "💎 Premium — 500 ★ (~999 ₽) · 30 дней",
        reply_markup=_gift_plans_kb(),
    )


# ── Create invoice ─────────────────────────────────────────────────────────────

@router.callback_query(F.data.startswith("gift:buy:"))
async def cb_gift_buy(call: CallbackQuery) -> None:
    plan_key = call.data.split(":")[2]
    cfg = GIFT_PLANS.get(plan_key)
    if not cfg:
        await call.answer("Неизвестный тариф")
        return
    await call.answer()
    await call.message.answer_invoice(
        title=f"🎁 Подарок: {cfg['label']}",
        description=f"Подарочная подписка на 30 дней — {cfg['label'].split('—')[0].strip()}",
        payload=f"gift:{plan_key}:{cfg['days']}",
        currency="XTR",
        prices=[LabeledPrice(label=cfg["label"], amount=cfg["stars"])],
    )


# ── Activate gift code ─────────────────────────────────────────────────────────

@router.message(Command("gift"))
async def cmd_gift(message: Message, user: User, session: AsyncSession) -> None:
    parts = message.text.split(maxsplit=1)
    if len(parts) < 2:
        await message.answer(
            "🎁 <b>Активация подарка</b>\n\n"
            "Используй: /gift КОД\n"
            "Пример: <code>/gift ABC123XYZ</code>"
        )
        return

    code_str = parts[1].strip().upper()
    gift = (await session.execute(
        select(GiftCode).where(GiftCode.code == code_str)
    )).scalar_one_or_none()

    if not gift:
        await message.answer("❌ Код не найден. Проверь правильность ввода.")
        return
    if gift.activated_at is not None:
        await message.answer("❌ Этот код уже был использован.")
        return
    if gift.gifter_id == user.id:
        await message.answer("❌ Нельзя активировать свой собственный подарок.")
        return

    # Activate
    now = datetime.now(timezone.utc)
    current_until = user.subscription_until
    if current_until and current_until.tzinfo is None:
        current_until = current_until.replace(tzinfo=timezone.utc)
    base = current_until if (current_until and current_until > now) else now
    user.subscription = gift.plan
    user.subscription_until = base + timedelta(days=gift.days)
    gift.activated_at = now
    gift.recipient_id = user.id
    await session.commit()

    plan_labels = {"basic": "⭐ Basic", "pro": "🚀 Pro", "premium": "💎 Premium"}
    label = plan_labels.get(gift.plan, gift.plan)
    until_str = user.subscription_until.strftime("%d.%m.%Y")

    await message.answer(
        f"🎁 <b>Подарок активирован!</b>\n\n"
        f"Тариф: <b>{label} — {gift.days} дней</b>\n"
        f"Действует до: <b>{until_str}</b>\n\n"
        "Приятного обучения! 🚀"
    )

    # Bonus +3 days to gifter
    try:
        async with async_session_maker() as ref_session:
            gifter = await ref_session.get(User, gift.gifter_id)
            if gifter:
                gifter_until = gifter.subscription_until
                if gifter_until and gifter_until.tzinfo is None:
                    gifter_until = gifter_until.replace(tzinfo=timezone.utc)
                g_base = gifter_until if (gifter_until and gifter_until > now) else now
                gifter.subscription_until = g_base + timedelta(days=GIFTER_BONUS_DAYS)
                await ref_session.commit()
                await message.bot.send_message(
                    gift.gifter_id,
                    f"🎁 Твой подарочный код активирован!\n"
                    f"Бонус: <b>+{GIFTER_BONUS_DAYS} дня</b> к твоей подписке 🎉"
                )
    except Exception:
        pass
