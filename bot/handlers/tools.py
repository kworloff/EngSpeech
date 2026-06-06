import base64
from datetime import date

from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.fsm.context import FSMContext
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)
from sqlalchemy.ext.asyncio import AsyncSession

from bot.filters.admin import ADMIN_ID
from bot.states.onboarding import Tools
from db.models import SubscriptionPlan, User
from services.ai_service import analyze_image
from services.context_store import _r
from services.token_service import TOKEN_COSTS, deduct_tokens
from services.vocab_service import save_words

router = Router()

# ── Лимиты инструментов ───────────────────────────────────────────────────────

TOOL_COSTS = {
    "image":   8,
    "grammar": 2,
    "rewrite": 3,
    "email":   5,
    "level":   2,
}

TOOL_DAILY_LIMITS = {
    SubscriptionPlan.BASIC:   {"image": 5, "grammar": 10, "rewrite": 3, "level": 10},
    SubscriptionPlan.PRO:     None,  # unlimited
    SubscriptionPlan.PREMIUM: None,  # unlimited
}


async def _get_tool_usage(user_id: int, tool: str) -> int:
    key = f"tools:{user_id}:{tool}:{date.today().isoformat()}"
    val = await _r().get(key)
    return int(val) if val else 0


async def _inc_tool_usage(user_id: int, tool: str) -> None:
    key = f"tools:{user_id}:{tool}:{date.today().isoformat()}"
    await _r().incr(key)
    await _r().expire(key, 86400)


async def _check_tool_access(
    user: User,
    tool: str,
    session: AsyncSession,
) -> tuple[bool, str]:
    """
    Returns (allowed, reason).
    reason: 'ok' | 'no_plan' | 'limit_no_tokens' | 'tokens_deducted'
    """
    if user.id == ADMIN_ID:
        return True, "ok"

    plan = user.subscription
    limits = TOOL_DAILY_LIMITS.get(plan)

    # Free — нет доступа
    if plan == SubscriptionPlan.FREE or (limits is not None and tool not in limits):
        return False, "no_plan"

    # Pro/Premium — безлимит
    if limits is None:
        await _inc_tool_usage(user.id, tool)
        return True, "ok"

    # Basic — проверяем дневной лимит
    daily_limit = limits.get(tool, 0)
    if daily_limit == 0:
        return False, "no_plan"

    usage = await _get_tool_usage(user.id, tool)
    if usage < daily_limit:
        await _inc_tool_usage(user.id, tool)
        return True, "ok"

    # Лимит исчерпан — пробуем токены
    cost = TOOL_COSTS.get(tool, 2)
    if user.tokens >= cost:
        ok = await deduct_tokens(session, user, f"tool_{tool}")
        if ok:
            await session.commit()
            return True, "tokens_deducted"

    return False, "limit_no_tokens"


def _paywall_kb(tool: str, has_tokens: bool, token_cost: int) -> InlineKeyboardMarkup:
    buttons = []
    if has_tokens:
        buttons.append([InlineKeyboardButton(
            text=f"🪙 Потратить {token_cost} токенов",
            callback_data=f"tools:token:{tool}",
            style="primary",
        )])
    buttons.append([InlineKeyboardButton(text="💎 Обновить тариф", callback_data="profile:plans")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def _tools_menu_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📸 Перевод картинок", callback_data="tools:open:image", style="primary")],
        [InlineKeyboardButton(text="✍️ Проверка грамматики", callback_data="tools:open:grammar")],
        [InlineKeyboardButton(text="🔄 Рерайтер", callback_data="tools:open:rewrite")],
        [InlineKeyboardButton(text="📧 Email помощник", callback_data="tools:open:email")],
        [InlineKeyboardButton(text="🔍 Анализ уровня текста", callback_data="tools:open:level")],
    ])


def _word_buttons_kb(vocab: list[dict], saved: set[int] | None = None) -> InlineKeyboardMarkup:
    saved = saved or set()
    buttons = []
    for i, w in enumerate(vocab):
        text = f"✅ {w['word']}" if i in saved else f"＋ {w['word']}"
        buttons.append(InlineKeyboardButton(text=text, callback_data=f"tools:image:word:{i}"))
    # 3 per row
    rows = [buttons[i:i+3] for i in range(0, len(buttons), 3)]
    return InlineKeyboardMarkup(inline_keyboard=rows)


# ── Главное меню инструментов ─────────────────────────────────────────────────

@router.message(F.text == "🛠 Инструменты")
async def menu_tools(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer(
        "🛠 <b>Инструменты</b>\n\n"
        "Полезные утилиты для повседневного английского:\n\n"
        "📸 <b>Перевод картинок</b> — фото меню, вывески, скриншоты\n"
        "✍️ <b>Проверка грамматики</b> — разбор ошибок в тексте\n"
        "🔄 <b>Рерайтер</b> — формальнее, разговорнее, как носитель\n"
        "📧 <b>Email помощник</b> — профессиональное письмо по описанию\n"
        "🔍 <b>Анализ уровня</b> — CEFR уровень любого текста\n",
        reply_markup=_tools_menu_kb(),
    )


# ── Заглушки для пока нереализованных инструментов ────────────────────────────

@router.callback_query(F.data.in_({"tools:open:grammar", "tools:open:rewrite", "tools:open:email", "tools:open:level"}))
async def cb_tool_coming_soon(call: CallbackQuery) -> None:
    names = {
        "tools:open:grammar": "✍️ Проверка грамматики",
        "tools:open:rewrite": "🔄 Рерайтер",
        "tools:open:email":   "📧 Email помощник",
        "tools:open:level":   "🔍 Анализ уровня текста",
    }
    await call.answer(f"{names[call.data]} — скоро будет доступно!", show_alert=True)


# ── 9.1 Перевод картинок ──────────────────────────────────────────────────────

@router.callback_query(F.data == "tools:open:image")
async def cb_open_image_tool(call: CallbackQuery, user: User, session: AsyncSession, state: FSMContext) -> None:
    try:
        await call.answer()
    except Exception:
        pass
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except TelegramBadRequest:
        pass

    plan = user.subscription
    cost = TOOL_COSTS["image"]

    if plan == SubscriptionPlan.FREE:
        await call.message.answer(
            f"🔒 <b>Перевод картинок</b> — доступно с тарифа Basic.\n\n"
            f"Или потрать <b>{cost} токенов</b> (у тебя: {user.tokens} 🪙)",
            reply_markup=_paywall_kb("image", user.tokens >= cost, cost),
        )
        return

    await state.set_state(Tools.waiting_image)
    usage = await _get_tool_usage(user.id, "image")
    limits = TOOL_DAILY_LIMITS.get(plan)
    limit_str = ""
    if limits:
        daily = limits.get("image", 0)
        limit_str = f"\n<i>Использовано сегодня: {usage}/{daily}</i>"

    await call.message.answer(
        f"📸 <b>Перевод картинок</b>\n\n"
        f"Пришли фото — меню в ресторане, вывеску, скриншот переписки, страницу книги.\n"
        f"Вытащу текст, переведу и подберу слова для словаря.{limit_str}"
    )


@router.callback_query(F.data == "tools:token:image")
async def cb_image_token_pay(call: CallbackQuery, user: User, session: AsyncSession, state: FSMContext) -> None:
    try:
        await call.answer()
    except Exception:
        pass

    cost = TOOL_COSTS["image"]
    if user.tokens < cost:
        await call.answer(f"Недостаточно токенов. Нужно {cost} 🪙", show_alert=True)
        return

    ok = await deduct_tokens(session, user, "tool_image")
    if not ok:
        await call.answer("Не удалось списать токены.", show_alert=True)
        return
    await session.commit()

    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except TelegramBadRequest:
        pass

    await state.set_state(Tools.waiting_image)
    await call.message.answer(
        f"📸 <b>Перевод картинок</b>\n\n"
        f"Списано <b>{cost} токенов</b>. Баланс: {user.tokens} 🪙\n\n"
        "Пришли фото 👇"
    )


@router.message(Tools.waiting_image, F.photo)
async def handle_image(message: Message, user: User, session: AsyncSession, state: FSMContext) -> None:
    allowed, reason = await _check_tool_access(user, "image", session)

    if not allowed:
        cost = TOOL_COSTS["image"]
        if reason == "no_plan":
            await message.answer(
                f"🔒 Перевод картинок доступен с тарифа Basic.\n\n"
                f"Или потрать <b>{cost} токенов</b> (у тебя: {user.tokens} 🪙)",
                reply_markup=_paywall_kb("image", user.tokens >= cost, cost),
            )
        else:
            limits = TOOL_DAILY_LIMITS.get(user.subscription, {}) or {}
            daily = limits.get("image", 0)
            await message.answer(
                f"📸 Лимит на сегодня исчерпан ({daily}/день).\n\n"
                f"Потрать <b>{cost} токенов</b> или обнови тариф 👇",
                reply_markup=_paywall_kb("image", user.tokens >= cost, cost),
            )
        return

    if reason == "tokens_deducted":
        cost = TOOL_COSTS["image"]
        await message.answer(f"🪙 Списано {cost} токенов. Баланс: {user.tokens}")

    wait_msg = await message.answer("📸 Анализирую изображение...")
    await message.bot.send_chat_action(message.chat.id, "typing")

    # Скачиваем фото (берём наибольший размер)
    photo = message.photo[-1]
    file = await message.bot.get_file(photo.file_id)
    file_bytes = await message.bot.download_file(file.file_path)
    image_b64 = base64.b64encode(file_bytes.read()).decode()

    result_text, vocab = await analyze_image(image_b64, level=user.level)

    await wait_msg.delete()
    await state.clear()

    if vocab:
        await state.update_data(pending_vocab=vocab, saved_word_indices=[])
        await message.answer(result_text, reply_markup=_word_buttons_kb(vocab))
    else:
        await message.answer(result_text)


@router.message(Tools.waiting_image, ~F.photo)
async def handle_image_wrong(message: Message) -> None:
    if message.text and message.text.startswith("/"):
        return
    await message.answer("📸 Пожалуйста, пришли фотографию.")


@router.callback_query(F.data.startswith("tools:image:word:"))
async def cb_save_image_word(call: CallbackQuery, user: User, session: AsyncSession, state: FSMContext) -> None:
    idx = int(call.data.split(":")[-1])

    data = await state.get_data()
    vocab = data.get("pending_vocab", [])
    saved_indices: list = data.get("saved_word_indices", [])

    if not vocab or idx >= len(vocab):
        await call.answer("Слова недоступны, отправь картинку заново.", show_alert=True)
        return

    if idx in saved_indices:
        await call.answer("Это слово уже в словаре ✅")
        return

    word = vocab[idx]
    added = await save_words(session, user.id, [word])
    saved_indices = saved_indices + [idx]
    await state.update_data(saved_word_indices=saved_indices)

    if added:
        await call.answer(f"✅ «{word['word']}» добавлено в словарь!")
    else:
        await call.answer(f"📖 «{word['word']}» уже есть в словаре.")

    try:
        await call.message.edit_reply_markup(
            reply_markup=_word_buttons_kb(vocab, set(saved_indices))
        )
    except TelegramBadRequest:
        pass
