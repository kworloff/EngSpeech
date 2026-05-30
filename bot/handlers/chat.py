import time

from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from bot.filters.admin import ADMIN_ID
from bot.keyboards.main_kb import MENU_BUTTONS, chat_actions, upgrade_inline
from bot.states.onboarding import Chat
from db.models import SubscriptionPlan, User
from services.ai_service import assess, chat, clarify_meaning, extract_words, start_topic
from services.vocab_service import save_words

router = Router()

_contexts: dict[int, list[dict]] = {}
_last_bot_msg: dict[int, int] = {}
_last_activity: dict[int, float] = {}
_last_user_msg: dict[int, str] = {}  # последнее сообщение пользователя для clarify

MAX_CONTEXT = 10
SESSION_TIMEOUT = 30 * 60  # 30 минут → новый диалог

# 75% от лимита плана — остальное резерв для других фич
CHAT_LIMITS = {
    SubscriptionPlan.FREE:    15,   # 75% от 20
    SubscriptionPlan.BASIC:   150,  # 75% от 200
    SubscriptionPlan.PRO:     None,
    SubscriptionPlan.PREMIUM: None,
}


def _is_cyrillic(text: str) -> bool:
    letters = [c for c in text if c.isalpha()]
    if not letters:
        return False
    cyrillic = sum(1 for c in letters if "Ѐ" <= c <= "ӿ")
    return cyrillic / len(letters) > 0.5


def _reset_context(user_id: int) -> None:
    _contexts.pop(user_id, None)
    _last_activity.pop(user_id, None)


async def _clear_last_keyboard(bot, chat_id: int, user_id: int) -> None:
    msg_id = _last_bot_msg.pop(user_id, None)
    if msg_id is None:
        return
    try:
        await bot.edit_message_reply_markup(chat_id=chat_id, message_id=msg_id, reply_markup=None)
    except TelegramBadRequest:
        pass


async def _send_assessment(message: Message, user: User) -> None:
    context = _contexts.get(user.id, [])
    user_msgs = [m for m in context if m["role"] == "user"]
    if len(user_msgs) < 3:
        return
    use_pro = user.subscription in (SubscriptionPlan.PRO, SubscriptionPlan.PREMIUM)
    await message.bot.send_chat_action(message.chat.id, "typing")
    try:
        result = await assess(context, use_pro=use_pro)
        await message.answer(f"📊 <b>Оценка сессии</b>\n\n{result}")
    except Exception:
        pass


@router.message(Command("assess"))
async def cmd_assess(message: Message, user: User) -> None:
    context = _contexts.get(user.id, [])
    if len([m for m in context if m["role"] == "user"]) < 3:
        await message.answer("✏️ Напиши ещё хотя бы <b>3 сообщения</b> — тогда смогу дать оценку.")
        return
    await message.answer("⏳ Анализирую переписку...")
    await _send_assessment(message, user)


@router.message(Command("newchat"))
async def cmd_newchat(message: Message, user: User) -> None:
    await _send_assessment(message, user)
    _reset_context(user.id)
    await _clear_last_keyboard(message.bot, message.chat.id, user.id)
    await message.answer("🔄 <b>Новый диалог начат.</b>\nИстория очищена.")


@router.message(F.text & ~F.text.startswith("/") & ~F.text.in_(MENU_BUTTONS))
async def handle_message(message: Message, user: User, session: AsyncSession) -> None:
    user_id = user.id
    now = time.time()

    await _clear_last_keyboard(message.bot, message.chat.id, user_id)

    # авто-сброс после паузы
    last = _last_activity.get(user_id)
    if last and now - last > SESSION_TIMEOUT:
        _reset_context(user_id)
        await message.answer("🔄 <b>Новый диалог</b> — прошло больше 30 минут.")

    # проверка чат-лимита (75% от плана), админ освобождён
    if user.id == ADMIN_ID:
        chat_limit = None
    else:
        chat_limit = CHAT_LIMITS.get(user.subscription)
    if chat_limit is not None and user.messages_today >= chat_limit:
        remaining = (
            20 if user.subscription == SubscriptionPlan.FREE else 200
        ) - user.messages_today
        await message.answer(
            "⚠️ <b>Лимит чата на сегодня исчерпан</b>\n\n"
            f"Чат использует до 75% дневного лимита — остаток зарезервирован "
            f"для словаря и других функций.\n\n"
            f"Осталось сообщений сегодня: <b>{max(remaining, 0)}</b>\n\n"
            "Хочешь больше? Подними план 👇",
            reply_markup=upgrade_inline(),
        )
        return

    _last_activity[user_id] = now
    use_pro = user.subscription in (SubscriptionPlan.PRO, SubscriptionPlan.PREMIUM)

    # Если пользователь написал по-русски — воспринимаем как тему для диалога
    if _is_cyrillic(message.text):
        _reset_context(user_id)
        await _clear_last_keyboard(message.bot, message.chat.id, user_id)
        await message.bot.send_chat_action(message.chat.id, "typing")
        reply = await start_topic(
            topic_ru=message.text,
            level=user.level,
            use_pro=use_pro,
            weak_topics=user.weak_topics or [],
        )
        context = _contexts.setdefault(user_id, [])
        context.append({"role": "assistant", "content": reply})
        user.messages_today += 1
        await session.commit()
        try:
            sent = await message.answer(reply, reply_markup=chat_actions())
        except Exception:
            sent = await message.answer(reply, parse_mode=None, reply_markup=chat_actions())
        _last_bot_msg[user_id] = sent.message_id
        return

    _last_user_msg[user_id] = message.text

    context = _contexts.setdefault(user_id, [])
    context.append({"role": "user", "content": message.text})
    if len(context) > MAX_CONTEXT:
        context.pop(0)

    await message.bot.send_chat_action(message.chat.id, "typing")
    reply = await chat(context, level=user.level, use_pro=use_pro, weak_topics=user.weak_topics or [])

    context.append({"role": "assistant", "content": reply})

    user.messages_today += 1
    await session.commit()

    try:
        sent = await message.answer(reply, reply_markup=chat_actions())
    except Exception:
        sent = await message.answer(reply, parse_mode=None, reply_markup=chat_actions())
    _last_bot_msg[user_id] = sent.message_id


async def _answer(call: CallbackQuery, text: str = "", alert: bool = False) -> None:
    try:
        await call.answer(text, show_alert=alert)
    except TelegramBadRequest:
        pass


# ── Инструменты (используются из раздела Словарь / будущего раздела) ───────────

@router.callback_query(F.data == "chat:explain")
async def cb_explain(call: CallbackQuery, user: User) -> None:
    context = _contexts.get(user.id, [])
    if not context:
        await _answer(call, "Начни диалог — напиши что-нибудь по-английски.", alert=True)
        return
    await _answer(call)

    context.append({"role": "user", "content": "Please explain your last response in more detail, simply and clearly. Answer in the same language as before."})
    use_pro = user.subscription in (SubscriptionPlan.PRO, SubscriptionPlan.PREMIUM)

    await call.message.bot.send_chat_action(call.message.chat.id, "typing")
    reply = await chat(context, level=user.level, use_pro=use_pro, weak_topics=user.weak_topics or [])
    context.append({"role": "assistant", "content": reply})

    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except TelegramBadRequest:
        pass

    sent = await call.message.answer(reply, reply_markup=chat_actions())
    _last_bot_msg[user.id] = sent.message_id


@router.callback_query(F.data == "chat:rephrase")
async def cb_rephrase(call: CallbackQuery, user: User) -> None:
    context = _contexts.get(user.id, [])
    if not context:
        await _answer(call, "Начни диалог — напиши что-нибудь по-английски.", alert=True)
        return
    await _answer(call)

    context.append({"role": "user", "content": "Please rephrase your last response using different words and sentence structure."})
    use_pro = user.subscription in (SubscriptionPlan.PRO, SubscriptionPlan.PREMIUM)

    await call.message.bot.send_chat_action(call.message.chat.id, "typing")
    reply = await chat(context, level=user.level, use_pro=use_pro, weak_topics=user.weak_topics or [])
    context.append({"role": "assistant", "content": reply})

    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except TelegramBadRequest:
        pass

    sent = await call.message.answer(reply, reply_markup=chat_actions())
    _last_bot_msg[user.id] = sent.message_id


@router.callback_query(F.data == "chat:vocab")
async def cb_vocab(call: CallbackQuery, user: User, session: AsyncSession) -> None:
    context = _contexts.get(user.id, [])
    last_reply = next((m["content"] for m in reversed(context) if m["role"] == "assistant"), None)
    if not last_reply:
        await _answer(call, "Начни диалог — напиши что-нибудь по-английски.", alert=True)
        return
    await _answer(call)

    await call.message.bot.send_chat_action(call.message.chat.id, "typing")
    words = await extract_words(last_reply, level=user.level, weak_topics=user.weak_topics or [])

    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except TelegramBadRequest:
        pass

    if not words:
        await call.message.answer("Не удалось извлечь слова. Попробуй ещё раз.", reply_markup=chat_actions())
        return

    saved = await save_words(session, user.id, words)

    lines = []
    for w in words:
        trans = f" [{w['transcription']}]" if w.get("transcription") else ""
        example = f"\n   💬 <i>{w['example']}</i>" if w.get("example") else ""
        lines.append(f"• <b>{w['word']}</b>{trans} — {w['translation']}{example}")

    saved_note = f"\n\n✅ Сохранено в словарь: <b>{saved}</b> новых слов" if saved else ""
    reply_text = "📚 <b>Слова из этого ответа:</b>\n\n" + "\n\n".join(lines) + saved_note

    sent = await call.message.answer(reply_text, reply_markup=chat_actions())
    _last_bot_msg[user.id] = sent.message_id


@router.callback_query(F.data == "chat:assess")
async def cb_assess(call: CallbackQuery, user: User) -> None:
    context = _contexts.get(user.id, [])
    if len([m for m in context if m["role"] == "user"]) < 3:
        await _answer(call, "Напиши ещё хотя бы 3 сообщения для оценки.", alert=True)
        return
    await _answer(call)
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except TelegramBadRequest:
        pass
    await call.message.bot.send_chat_action(call.message.chat.id, "typing")
    use_pro = user.subscription in (SubscriptionPlan.PRO, SubscriptionPlan.PREMIUM)
    result = await assess(context, use_pro=use_pro)
    await call.message.answer(f"📊 <b>Оценка сессии</b>\n\n{result}")


@router.callback_query(F.data == "chat:newchat")
async def cb_newchat(call: CallbackQuery, user: User) -> None:
    await _answer(call)
    await _send_assessment(call.message, user)
    _reset_context(user.id)
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except TelegramBadRequest:
        pass
    await call.message.answer("🔄 <b>Новый диалог начат.</b>\nИстория очищена.")


@router.callback_query(F.data == "chat:clarify")
async def cb_clarify(call: CallbackQuery, user: User, state: FSMContext) -> None:
    last = _last_user_msg.get(user.id)
    if not last:
        await _answer(call, "Сначала напиши что-нибудь по-английски.", alert=True)
        return
    await _answer(call)
    await state.set_state(Chat.waiting_clarification)
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except TelegramBadRequest:
        pass
    await call.message.answer(
        "💭 <b>Что ты имел в виду?</b>\n\n"
        f"Твоя фраза: <blockquote>{last}</blockquote>\n"
        "Напиши по-русски — что хотел сказать, и я покажу как это правильно выразить по-английски."
    )


@router.message(Chat.waiting_clarification, F.text & ~F.text.startswith("/"))
async def handle_clarification(message: Message, user: User, state: FSMContext) -> None:
    await state.clear()
    original = _last_user_msg.get(user.id, "")
    use_pro = user.subscription in (SubscriptionPlan.PRO, SubscriptionPlan.PREMIUM)

    await message.bot.send_chat_action(message.chat.id, "typing")
    reply = await clarify_meaning(
        original_attempt=original,
        russian_meaning=message.text,
        level=user.level,
        use_pro=use_pro,
    )
    sent = await message.answer(reply, reply_markup=chat_actions())
    _last_bot_msg[user.id] = sent.message_id
