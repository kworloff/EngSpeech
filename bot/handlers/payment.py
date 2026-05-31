from datetime import datetime, timedelta, timezone

from aiogram import F, Router
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    LabeledPrice,
    Message,
    PreCheckoutQuery,
)
from sqlalchemy.ext.asyncio import AsyncSession

from db.models import SubscriptionPlan, User
from db.session import async_session_maker
from services.crypto_service import create_invoice, get_invoice

router = Router()

PLAN_CONFIG = {
    "basic": {
        "label": "⭐ Basic — 30 дней",
        "description": "200 сообщений + 50 голосовых в день",
        "days": 30,
        "stars": 150,
        "plan": SubscriptionPlan.BASIC,
    },
    "pro": {
        "label": "🚀 Pro — 30 дней",
        "description": "Безлимит · GPT-5.4-nano · Персональная память",
        "days": 30,
        "stars": 250,
        "plan": SubscriptionPlan.PRO,
    },
    "premium": {
        "label": "💎 Premium — 30 дней",
        "description": "Всё из Pro + Аналитика + Приоритетный ответ",
        "days": 30,
        "stars": 500,
        "plan": SubscriptionPlan.PREMIUM,
    },
}

CRYPTO_PRICES = {"basic": "299", "pro": "499", "premium": "999"}


def _stars_plans_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="⭐ Basic — 150 ★", callback_data="sub:basic")],
        [InlineKeyboardButton(text="🚀 Pro — 250 ★", callback_data="sub:pro", style="primary")],
        [InlineKeyboardButton(text="💎 Premium — 500 ★", callback_data="sub:premium", style="success")],
    ])


def _crypto_plans_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="⭐ Basic — 299 ₽", callback_data="crypto:buy:basic")],
        [InlineKeyboardButton(text="🚀 Pro — 499 ₽", callback_data="crypto:buy:pro", style="primary")],
        [InlineKeyboardButton(text="💎 Premium — 999 ₽", callback_data="crypto:buy:premium", style="success")],
    ])


async def _activate_subscription(
    user: User,
    session: AsyncSession,
    plan_key: str,
    days: int,
) -> None:
    cfg = PLAN_CONFIG[plan_key]
    now = datetime.now(timezone.utc)
    current_until = user.subscription_until
    if current_until and current_until.tzinfo is None:
        current_until = current_until.replace(tzinfo=timezone.utc)
    base = current_until if (current_until and current_until > now) else now
    user.subscription = cfg["plan"]
    user.subscription_until = base + timedelta(days=days)
    user.subscription_via_promo = False
    await session.commit()

    # Бонус рефереру +7 дней
    if user.referred_by:
        try:
            async with async_session_maker() as ref_session:
                referrer = await ref_session.get(User, user.referred_by)
                if referrer and referrer.subscription != SubscriptionPlan.FREE:
                    ref_until = referrer.subscription_until
                    if ref_until and ref_until.tzinfo is None:
                        ref_until = ref_until.replace(tzinfo=timezone.utc)
                    ref_base = ref_until if (ref_until and ref_until > now) else now
                    referrer.subscription_until = ref_base + timedelta(days=7)
                    await ref_session.commit()
        except Exception:
            pass


# ── Telegram Stars ─────────────────────────────────────────────────────────────

@router.callback_query(F.data == "sub:stars_menu")
async def cb_stars_menu(call: CallbackQuery) -> None:
    await call.answer()
    await call.message.answer(
        "⭐ <b>Оплата Telegram Stars</b>\n\n"
        "Basic — 150 ★  (~299 ₽) · 30 дней\n"
        "Pro — 250 ★  (~499 ₽) · 30 дней\n"
        "Premium — 500 ★  (~999 ₽) · 30 дней",
        reply_markup=_stars_plans_kb(),
    )


@router.callback_query(F.data.in_({"sub:basic", "sub:pro", "sub:premium"}))
async def cb_buy_stars(call: CallbackQuery) -> None:
    plan_key = call.data.split(":")[1]
    cfg = PLAN_CONFIG[plan_key]
    await call.answer()
    await call.message.answer_invoice(
        title=cfg["label"],
        description=cfg["description"],
        payload=f"{plan_key}:{cfg['days']}",
        currency="XTR",
        prices=[LabeledPrice(label=cfg["label"], amount=cfg["stars"])],
    )


@router.pre_checkout_query()
async def pre_checkout(query: PreCheckoutQuery) -> None:
    await query.answer(ok=True)


@router.message(F.successful_payment)
async def successful_payment(message: Message, user: User, session: AsyncSession) -> None:
    payload = message.successful_payment.invoice_payload
    plan_key, days_str = payload.split(":")
    cfg = PLAN_CONFIG.get(plan_key)
    if not cfg:
        return

    await _activate_subscription(user, session, plan_key, int(days_str))

    until_str = user.subscription_until.strftime("%d.%m.%Y")
    await message.answer(
        f"✅ <b>Подписка активирована!</b>\n\n"
        f"Тариф: <b>{cfg['label']}</b>\n"
        f"Действует до: <b>{until_str}</b>\n\n"
        "Приятного обучения! 🚀",
    )


# ── CryptoPay ──────────────────────────────────────────────────────────────────

@router.callback_query(F.data == "sub:crypto_menu")
async def cb_crypto_menu(call: CallbackQuery) -> None:
    await call.answer()
    await call.message.answer(
        "💳 <b>Оплата криптовалютой</b>\n\n"
        "Выбери тариф — получишь ссылку для оплаты через CryptoPay.\n"
        "Принимаем USDT, TON, BTC, ETH.\n\n"
        "⭐ <b>Basic — 299 ₽</b> · 30 дней\n"
        "🚀 <b>Pro — 499 ₽</b> · 30 дней\n"
        "💎 <b>Premium — 999 ₽</b> · 30 дней",
        reply_markup=_crypto_plans_kb(),
    )


@router.callback_query(F.data.startswith("crypto:buy:"))
async def cb_crypto_buy(call: CallbackQuery, user: User) -> None:
    plan_key = call.data.split(":")[2]
    if plan_key not in PLAN_CONFIG:
        await call.answer("Неизвестный тариф.", show_alert=True)
        return

    await call.answer()
    await call.message.bot.send_chat_action(call.message.chat.id, "typing")

    try:
        invoice = await create_invoice(plan_key, user.id)
    except Exception as e:
        await call.message.answer(f"❌ Ошибка при создании инвойса:\n<code>{e}</code>")
        return

    invoice_id = invoice["invoice_id"]
    pay_url = invoice.get("bot_invoice_url") or invoice.get("pay_url") or invoice.get("url", "")
    price = CRYPTO_PRICES[plan_key]
    cfg = PLAN_CONFIG[plan_key]

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="💳 Оплатить", url=pay_url)],
        [InlineKeyboardButton(
            text="✅ Я оплатил",
            callback_data=f"crypto:check:{invoice_id}:{plan_key}",
            style="success",
        )],
    ])
    await call.message.answer(
        f"💳 <b>Инвойс создан</b>\n\n"
        f"Тариф: <b>{cfg['label']}</b>\n"
        f"Сумма: <b>{price} ₽</b> (эквивалент в крипте)\n"
        f"Инвойс действует <b>1 час</b>\n\n"
        "Нажми кнопку ниже для оплаты, затем «✅ Я оплатил».",
        reply_markup=kb,
    )


@router.callback_query(F.data.startswith("crypto:check:"))
async def cb_crypto_check(call: CallbackQuery, user: User, session: AsyncSession) -> None:
    parts = call.data.split(":")
    invoice_id = int(parts[2])
    plan_key = parts[3]
    cfg = PLAN_CONFIG.get(plan_key)
    if not cfg:
        await call.answer("Ошибка тарифа.", show_alert=True)
        return

    await call.answer("Проверяю оплату...")

    try:
        invoice = await get_invoice(invoice_id)
    except Exception:
        await call.answer("Не удалось проверить оплату. Попробуй через минуту.", show_alert=True)
        return

    status = invoice.get("status")

    if status == "paid":
        # Проверяем что инвойс для этого пользователя
        payload = invoice.get("payload", "")
        parts_p = payload.split(":")
        if len(parts_p) >= 3 and int(parts_p[2]) != user.id:
            await call.answer("Этот инвойс не твой.", show_alert=True)
            return

        await _activate_subscription(user, session, plan_key, cfg["days"])

        try:
            await call.message.edit_reply_markup(reply_markup=None)
        except Exception:
            pass

        until_str = user.subscription_until.strftime("%d.%m.%Y")
        await call.message.answer(
            f"✅ <b>Оплата подтверждена!</b>\n\n"
            f"Тариф: <b>{cfg['label']}</b>\n"
            f"Действует до: <b>{until_str}</b>\n\n"
            "Приятного обучения! 🚀",
        )
    elif status == "expired":
        await call.answer("Инвойс истёк. Создай новый.", show_alert=True)
    else:
        await call.answer("Оплата ещё не прошла. Попробуй через минуту.", show_alert=True)
