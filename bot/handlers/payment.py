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

from db.models import GiftCode, Payment, SubscriptionPlan, User
from db.session import async_session_maker
from services.crypto_service import create_invoice, get_invoice
from services.platega_service import create_sbp_payment, get_sbp_payment
from services.funnel_service import log_event
from services.token_service import TOKEN_PACKS, add_tokens

router = Router()

PLAN_CONFIG = {
    "basic": {
        "label": "⭐ Basic — 30 дней",
        "description": "160 сообщений + 40 голосовых в день",
        "days": 30,
        "stars": 50,
        "plan": SubscriptionPlan.BASIC,
    },
    "pro": {
        "label": "🚀 Pro — 30 дней",
        "description": "Безлимит · GPT-5.4-nano · Персональная память · Голосовые без лимита",
        "days": 30,
        "stars": 125,
        "plan": SubscriptionPlan.PRO,
    },
    "pro_year": {
        "label": "🚀 Pro — 365 дней (–33%)",
        "description": "Безлимит · GPT-5.4-nano · Персональная память · Голосовые без лимита · Выгода 33%",
        "days": 365,
        "stars": 990,
        "plan": SubscriptionPlan.PRO,
    },
    "premium": {
        "label": "💎 Premium — 30 дней",
        "description": "Всё из Pro + Аналитика + Голос без лимитов + Экзамены + Персональный план",
        "days": 30,
        "stars": 250,
        "plan": SubscriptionPlan.PREMIUM,
    },
}

CRYPTO_PRICES = {"basic": "99", "pro": "250", "pro_year": "1990", "premium": "499"}
SBP_PRICES = {"basic": 99, "pro": 250, "pro_year": 1990, "premium": 499}

CRYPTO_TOKEN_PRICES = {k: v["rub"] for k, v in TOKEN_PACKS.items()}


def _stars_plans_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="⭐ Basic — 50 ★", callback_data="sub:basic")],
        [InlineKeyboardButton(text="🚀 Pro — 125 ★ / мес", callback_data="sub:pro", style="primary")],
        [InlineKeyboardButton(text="🚀 Pro Год — 990 ★ (–33%)", callback_data="sub:pro_year", style="primary")],
        [InlineKeyboardButton(text="💎 Premium — 250 ★", callback_data="sub:premium", style="success")],
    ])


def _stars_tokens_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🪙 250 токенов — 25 ★", callback_data="tok:stars:tokens_sm")],
        [InlineKeyboardButton(text="🪙 500 токенов — 50 ★", callback_data="tok:stars:tokens_md", style="primary")],
        [InlineKeyboardButton(text="🪙 1000 токенов — 100 ★", callback_data="tok:stars:tokens_lg", style="success")],
    ])


def _sbp_tokens_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🪙 250 токенов — 49 ₽", callback_data="tok:sbp:tokens_sm")],
        [InlineKeyboardButton(text="🪙 500 токенов — 99 ₽", callback_data="tok:sbp:tokens_md", style="primary")],
        [InlineKeyboardButton(text="🪙 1000 токенов — 199 ₽", callback_data="tok:sbp:tokens_lg", style="success")],
    ])


def _crypto_tokens_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🪙 250 токенов — 49 ₽", callback_data="tok:crypto:tokens_sm")],
        [InlineKeyboardButton(text="🪙 500 токенов — 99 ₽", callback_data="tok:crypto:tokens_md", style="primary")],
        [InlineKeyboardButton(text="🪙 1000 токенов — 199 ₽", callback_data="tok:crypto:tokens_lg", style="success")],
    ])


def _crypto_plans_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="⭐ Basic — 99 ₽", callback_data="crypto:buy:basic")],
        [InlineKeyboardButton(text="🚀 Pro — 250 ₽ / мес", callback_data="crypto:buy:pro", style="primary")],
        [InlineKeyboardButton(text="🚀 Pro Год — 1990 ₽ (–33%)", callback_data="crypto:buy:pro_year", style="primary")],
        [InlineKeyboardButton(text="💎 Premium — 499 ₽", callback_data="crypto:buy:premium", style="success")],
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
        "Basic — 50 ★  (~99 ₽) · 30 дней\n"
        "Pro — 125 ★  (~250 ₽) · 30 дней\n"
        "Pro Год — 990 ★  (~1990 ₽) · экономия 33%\n"
        "Premium — 250 ★  (~499 ₽) · 30 дней",
        reply_markup=_stars_plans_kb(),
    )


@router.callback_query(F.data.in_({"sub:basic", "sub:pro", "sub:pro_year", "sub:premium"}))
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
    import random, string
    payload = message.successful_payment.invoice_payload
    parts = payload.split(":")

    # Токены: payload = "tokens:tokens_md"
    if parts[0] == "tokens":
        pack_key = parts[1]
        pack = TOKEN_PACKS.get(pack_key)
        if not pack:
            return
        await add_tokens(session, user, pack["tokens"], f"purchase:{pack_key}")
        await log_event(session, user.id, "tokens_bought")
        session.add(Payment(user_id=user.id, amount=float(pack["stars"]), currency="XTR", method="stars", plan=pack_key))
        await session.commit()
        await message.answer(
            f"✅ <b>Токены зачислены!</b>\n\n"
            f"Добавлено: <b>{pack['tokens']} токенов</b>\n"
            f"Баланс: <b>{user.tokens} токенов</b>\n\n"
            "1 текстовый обмен = 1 токен\n"
            "1 голосовой обмен = 6 токенов",
        )
        return

    # Подарочная подписка: payload = "gift:basic:30"
    if parts[0] == "gift":
        plan_key, days_str = parts[1], parts[2]
        cfg = PLAN_CONFIG.get(plan_key)
        if not cfg:
            return
        code = "".join(random.choices(string.ascii_uppercase + string.digits, k=10))
        session.add(GiftCode(
            code=code,
            gifter_id=user.id,
            plan=plan_key,
            days=int(days_str),
        ))
        await session.commit()
        await message.answer(
            f"🎁 <b>Подарочный код создан!</b>\n\n"
            f"Тариф: <b>{cfg['label']}</b>\n\n"
            f"Код: <code>{code}</code>\n\n"
            "Отправь этот код другу — он активирует через /gift КОД.\n"
            f"После активации ты получишь <b>+3 дня</b> к своей подписке 🎉",
        )
        return

    # Подписка: payload = "basic:30"
    plan_key, days_str = parts[0], parts[1]
    cfg = PLAN_CONFIG.get(plan_key)
    if not cfg:
        return

    await _activate_subscription(user, session, plan_key, int(days_str))
    await log_event(session, user.id, "subscription_bought")
    session.add(Payment(user_id=user.id, amount=float(cfg["stars"]), currency="XTR", method="stars", plan=plan_key))
    await session.commit()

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
        "⭐ <b>Basic — 99 ₽</b> · 30 дней\n"
        "🚀 <b>Pro — 250 ₽</b> · 30 дней\n"
        "🚀 <b>Pro Год — 1990 ₽</b> · 365 дней (–33%)\n"
        "💎 <b>Premium — 499 ₽</b> · 30 дней",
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


# ── Токены: меню ───────────────────────────────────────────────────────────────

@router.callback_query(F.data == "tokens:menu")
async def cb_tokens_menu(call: CallbackQuery, user: User) -> None:
    await call.answer()
    await call.message.answer(
        f"🪙 <b>Покупка токенов</b>\n\n"
        f"Твой баланс: <b>{user.tokens} токенов</b>\n\n"
        "Токены — дополнительные обмены сверх дневного лимита:\n"
        "• 1 текстовый обмен = 1 токен\n"
        "• 1 голосовой обмен = 6 токенов\n\n"
        "Токены не сгорают и переносятся на следующий день.\n\n"
        "💳 <b>Выбери способ оплаты:</b>",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🏦 СБП (₽)", callback_data="tokens:sbp_menu", style="primary")],
            [InlineKeyboardButton(text="⭐ Telegram Stars", callback_data="tokens:stars_menu")],
            [InlineKeyboardButton(text="💳 Криптовалюта", callback_data="tokens:crypto_menu")],
        ]),
    )


@router.callback_query(F.data == "tokens:stars_menu")
async def cb_tokens_stars_menu(call: CallbackQuery) -> None:
    await call.answer()
    await call.message.answer(
        "⭐ <b>Покупка токенов за Stars</b>\n\n"
        "250 токенов — 25 ★\n"
        "500 токенов — 50 ★\n"
        "1000 токенов — 100 ★",
        reply_markup=_stars_tokens_kb(),
    )


@router.callback_query(F.data == "tokens:crypto_menu")
async def cb_tokens_crypto_menu(call: CallbackQuery) -> None:
    await call.answer()
    await call.message.answer(
        "💳 <b>Покупка токенов криптовалютой</b>\n\n"
        "250 токенов — 49 ₽\n"
        "500 токенов — 99 ₽\n"
        "1000 токенов — 199 ₽",
        reply_markup=_crypto_tokens_kb(),
    )


@router.callback_query(F.data.startswith("tok:stars:"))
async def cb_buy_tokens_stars(call: CallbackQuery) -> None:
    pack_key = call.data.split(":")[2]
    pack = TOKEN_PACKS.get(pack_key)
    if not pack:
        await call.answer("Неизвестный пак.", show_alert=True)
        return
    await call.answer()
    await call.message.answer_invoice(
        title=pack["label"],
        description=pack["description"],
        payload=f"tokens:{pack_key}",
        currency="XTR",
        prices=[LabeledPrice(label=pack["label"], amount=pack["stars"])],
    )


@router.callback_query(F.data.startswith("tok:crypto:"))
async def cb_buy_tokens_crypto(call: CallbackQuery, user: User) -> None:
    pack_key = call.data.split(":")[2]
    pack = TOKEN_PACKS.get(pack_key)
    if not pack:
        await call.answer("Неизвестный пак.", show_alert=True)
        return
    await call.answer()
    await call.message.bot.send_chat_action(call.message.chat.id, "typing")

    try:
        invoice = await create_invoice(f"tok_{pack_key}", user.id, amount=pack["rub"])
    except Exception as e:
        await call.message.answer(f"❌ Ошибка при создании инвойса:\n<code>{e}</code>")
        return

    invoice_id = invoice["invoice_id"]
    pay_url = invoice.get("bot_invoice_url") or invoice.get("pay_url") or invoice.get("url", "")

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="💳 Оплатить", url=pay_url)],
        [InlineKeyboardButton(
            text="✅ Я оплатил",
            callback_data=f"tok:check:{invoice_id}:{pack_key}",
            style="success",
        )],
    ])
    await call.message.answer(
        f"💳 <b>Инвойс создан</b>\n\n"
        f"{pack['label']}\n"
        f"Сумма: <b>{pack['rub']} ₽</b> (эквивалент в крипте)\n"
        f"Инвойс действует <b>1 час</b>",
        reply_markup=kb,
    )


@router.callback_query(F.data.startswith("tok:check:"))
async def cb_check_tokens_crypto(call: CallbackQuery, user: User, session: AsyncSession) -> None:
    parts = call.data.split(":")
    invoice_id = int(parts[2])
    pack_key = parts[3]
    pack = TOKEN_PACKS.get(pack_key)
    if not pack:
        await call.answer("Ошибка пака.", show_alert=True)
        return

    await call.answer("Проверяю оплату...")

    try:
        invoice = await get_invoice(invoice_id)
    except Exception:
        await call.answer("Не удалось проверить. Попробуй через минуту.", show_alert=True)
        return

    status = invoice.get("status")

    if status == "paid":
        payload = invoice.get("payload", "")
        parts_p = payload.split(":")
        if len(parts_p) >= 2 and int(parts_p[-1]) != user.id:
            await call.answer("Этот инвойс не твой.", show_alert=True)
            return

        await add_tokens(session, user, pack["tokens"], f"purchase:{pack_key}")
        await log_event(session, user.id, "tokens_bought")
        await session.commit()

        try:
            await call.message.edit_reply_markup(reply_markup=None)
        except Exception:
            pass

        await call.message.answer(
            f"✅ <b>Оплата подтверждена!</b>\n\n"
            f"Добавлено: <b>{pack['tokens']} токенов</b>\n"
            f"Баланс: <b>{user.tokens} токенов</b>",
        )
    elif status == "expired":
        await call.answer("Инвойс истёк. Создай новый.", show_alert=True)
    else:
        await call.answer("Оплата ещё не прошла. Попробуй через минуту.", show_alert=True)


# ── СБП на токены (Platega) ────────────────────────────────────────────────────

@router.callback_query(F.data == "tokens:sbp_menu")
async def cb_tokens_sbp_menu(call: CallbackQuery) -> None:
    await call.answer()
    await call.message.answer(
        "🏦 <b>Покупка токенов через СБП</b>\n\n"
        "250 токенов — 49 ₽\n"
        "500 токенов — 99 ₽\n"
        "1000 токенов — 199 ₽\n\n"
        "<i>Оплата с любой карты РФ через СБП.</i>",
        reply_markup=_sbp_tokens_kb(),
    )


@router.callback_query(F.data.startswith("tok:sbp:"))
async def cb_tok_sbp_buy(call: CallbackQuery, user: User) -> None:
    pack_key = call.data.split(":")[2]
    pack = TOKEN_PACKS.get(pack_key)
    if not pack:
        await call.answer("Неизвестный пак.", show_alert=True)
        return

    await call.answer()
    await call.message.bot.send_chat_action(call.message.chat.id, "typing")

    amount = int(pack["rub"])

    try:
        tx = await create_sbp_payment(
            amount=amount,
            description=f"EngSpeech {pack['label']}",
            payload=f"tokens:{pack_key}:{user.id}",
        )
    except Exception as e:
        await call.message.answer(f"❌ Ошибка при создании платежа:\n<code>{e}</code>")
        return

    tx_id = tx.get("transactionId", "")
    pay_url = tx.get("url") or tx.get("redirect") or tx.get("payUrl") or tx.get("pay_url") or ""
    raw_expires = tx.get("expiresIn", "")
    try:
        h, m, _ = raw_expires.split(":")
        expires = f"{int(h) * 60 + int(m)} мин"
    except Exception:
        expires = "15 мин"

    if not pay_url:
        await call.message.answer(
            f"❌ Не удалось получить ссылку на оплату.\n\n"
            f"Ответ Platega: <code>{tx}</code>"
        )
        return

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🏦 Оплатить через СБП", url=pay_url)],
        [InlineKeyboardButton(
            text="✅ Я оплатил",
            callback_data=f"sbp_tok:check:{tx_id}:{pack_key}",
            style="success",
        )],
    ])
    await call.message.answer(
        f"🏦 <b>Платёж создан</b>\n\n"
        f"Пак: <b>{pack['label']}</b>\n"
        f"Сумма: <b>{amount} ₽</b>\n"
        f"Действует: <b>{expires}</b>\n\n"
        "Нажми кнопку ниже для оплаты, затем «✅ Я оплатил».",
        reply_markup=kb,
    )


@router.callback_query(F.data.startswith("sbp_tok:check:"))
async def cb_sbp_tok_check(call: CallbackQuery, user: User, session: AsyncSession) -> None:
    parts = call.data.split(":")
    # callback_data = "sbp_tok:check:{uuid}:{pack_key}"
    tx_id = parts[2]
    pack_key = parts[3]
    pack = TOKEN_PACKS.get(pack_key)
    if not pack:
        await call.answer("Ошибка пака.", show_alert=True)
        return

    await call.answer("Проверяю оплату...")

    try:
        tx = await get_sbp_payment(tx_id)
    except Exception:
        await call.answer("Не удалось проверить. Попробуй через минуту.", show_alert=True)
        return

    status = tx.get("status", "")

    if status == "CONFIRMED":
        payload = tx.get("payload", "")
        parts_p = payload.split(":")
        # payload = "tokens:{pack_key}:{user_id}"
        if len(parts_p) >= 3 and int(parts_p[-1]) != user.id:
            await call.answer("Этот платёж не твой.", show_alert=True)
            return

        await add_tokens(session, user, pack["tokens"], f"purchase:{pack_key}")
        await log_event(session, user.id, "tokens_bought")
        session.add(Payment(user_id=user.id, amount=float(pack["rub"]), currency="RUB", method="sbp", plan=pack_key))
        await session.commit()

        try:
            await call.message.edit_reply_markup(reply_markup=None)
        except Exception:
            pass

        await call.message.answer(
            f"✅ <b>Оплата подтверждена!</b>\n\n"
            f"Добавлено: <b>{pack['tokens']} токенов</b>\n"
            f"Баланс: <b>{user.tokens} токенов</b>",
        )
    elif status == "CANCELED":
        await call.answer("Платёж отменён. Создай новый.", show_alert=True)
    else:
        await call.answer("Оплата ещё не прошла. Попробуй через минуту.", show_alert=True)


# ── СБП (Platega) ──────────────────────────────────────────────────────────────

def _sbp_plans_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="⭐ Basic — 99 ₽", callback_data="sbp:buy:basic")],
        [InlineKeyboardButton(text="🚀 Pro — 250 ₽ / мес", callback_data="sbp:buy:pro", style="primary")],
        [InlineKeyboardButton(text="🚀 Pro Год — 1990 ₽ (–33%)", callback_data="sbp:buy:pro_year", style="primary")],
        [InlineKeyboardButton(text="💎 Premium — 499 ₽", callback_data="sbp:buy:premium", style="success")],
    ])


@router.callback_query(F.data == "sub:sbp_menu")
async def cb_sbp_menu(call: CallbackQuery) -> None:
    await call.answer()
    await call.message.answer(
        "🏦 <b>Оплата через СБП</b>\n\n"
        "Моментальный перевод через Систему Быстрых Платежей.\n"
        "Принимают все российские банки.\n\n"
        "⭐ <b>Basic — 99 ₽</b> · 30 дней\n"
        "🚀 <b>Pro — 250 ₽</b> · 30 дней\n"
        "🚀 <b>Pro Год — 1990 ₽</b> · 365 дней (экономия 33%)\n"
        "💎 <b>Premium — 499 ₽</b> · 30 дней",
        reply_markup=_sbp_plans_kb(),
    )


@router.callback_query(F.data.startswith("sbp:buy:"))
async def cb_sbp_buy(call: CallbackQuery, user: User) -> None:
    plan_key = call.data.split(":")[2]
    if plan_key not in PLAN_CONFIG:
        await call.answer("Неизвестный тариф.", show_alert=True)
        return

    await call.answer()
    await call.message.bot.send_chat_action(call.message.chat.id, "typing")

    cfg = PLAN_CONFIG[plan_key]
    amount = SBP_PRICES[plan_key]

    try:
        tx = await create_sbp_payment(
            amount=amount,
            description=f"EngSpeech {cfg['label']}",
            payload=f"{plan_key}:{user.id}",
        )
    except Exception as e:
        await call.message.answer(f"❌ Ошибка при создании платежа:\n<code>{e}</code>")
        return

    tx_id = tx.get("transactionId", "")
    pay_url = tx.get("url") or tx.get("redirect") or tx.get("payUrl") or tx.get("pay_url") or ""
    raw_expires = tx.get("expiresIn", "")
    try:
        h, m, _ = raw_expires.split(":")
        expires = f"{int(h) * 60 + int(m)} мин"
    except Exception:
        expires = "15 мин"

    if not pay_url:
        await call.message.answer(
            f"❌ Не удалось получить ссылку на оплату.\n\n"
            f"Ответ Platega: <code>{tx}</code>"
        )
        return

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🏦 Оплатить через СБП", url=pay_url)],
        [InlineKeyboardButton(
            text="✅ Я оплатил",
            callback_data=f"sbp:check:{tx_id}:{plan_key}",
            style="success",
        )],
    ])
    await call.message.answer(
        f"🏦 <b>Платёж создан</b>\n\n"
        f"Тариф: <b>{cfg['label']}</b>\n"
        f"Сумма: <b>{amount} ₽</b>\n"
        f"Действует: <b>{expires}</b>\n\n"
        "Нажми кнопку ниже для оплаты, затем «✅ Я оплатил».",
        reply_markup=kb,
    )


@router.callback_query(F.data.startswith("sbp:check:"))
async def cb_sbp_check(call: CallbackQuery, user: User, session: AsyncSession) -> None:
    parts = call.data.split(":")
    # callback_data = "sbp:check:{uuid}:{plan_key}"
    # UUID contains hyphens but no colons, so parts[2] is the UUID, parts[3] is plan_key
    tx_id = parts[2]
    plan_key = parts[3]
    cfg = PLAN_CONFIG.get(plan_key)
    if not cfg:
        await call.answer("Ошибка тарифа.", show_alert=True)
        return

    await call.answer("Проверяю оплату...")

    try:
        tx = await get_sbp_payment(tx_id)
    except Exception:
        await call.answer("Не удалось проверить. Попробуй через минуту.", show_alert=True)
        return

    status = tx.get("status", "")

    if status == "CONFIRMED":
        payload = tx.get("payload", "")
        parts_p = payload.split(":")
        if len(parts_p) >= 2 and int(parts_p[-1]) != user.id:
            await call.answer("Этот платёж не твой.", show_alert=True)
            return

        await _activate_subscription(user, session, plan_key, cfg["days"])
        await log_event(session, user.id, "subscription_bought")
        session.add(Payment(user_id=user.id, amount=float(SBP_PRICES[plan_key]), currency="RUB", method="sbp", plan=plan_key))
        await session.commit()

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
    elif status == "CANCELED":
        await call.answer("Платёж отменён. Создай новый.", show_alert=True)
    else:
        await call.answer("Оплата ещё не прошла. Попробуй через минуту.", show_alert=True)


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
        payload = invoice.get("payload", "")
        parts_p = payload.split(":")
        # payload = "plan_key:user_id"
        if len(parts_p) >= 2 and int(parts_p[-1]) != user.id:
            await call.answer("Этот инвойс не твой.", show_alert=True)
            return

        await _activate_subscription(user, session, plan_key, cfg["days"])
        await log_event(session, user.id, "subscription_bought")
        session.add(Payment(user_id=user.id, amount=float(CRYPTO_PRICES[plan_key]), currency="RUB", method="crypto", plan=plan_key))
        await session.commit()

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
