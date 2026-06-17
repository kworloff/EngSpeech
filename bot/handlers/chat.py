import asyncio
import time
from datetime import datetime, timezone

from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from bot.filters.admin import ADMIN_ID
from bot.keyboards.main_kb import MENU_BUTTONS, chat_actions, chat_more_kb, upgrade_inline, upsell_nudge_kb
from bot.states.onboarding import Chat
from core.config import settings
from db.models import SubscriptionPlan, User
from services import context_store
from services.ai_service import (
    assess,
    chat,
    clarify_meaning,
    extract_words,
    parse_chat_metrics,
    scenario_chat,
    start_topic,
    translate_word,
)
from services.funnel_service import log_event
from services.message_store import save_message
from services.vocab_service import save_words
from services.xp_service import (
    award_chat_xp_scored,
    award_xp,
    format_activity_notice,
    process_activity,
)

router = Router()

# UI-only, не критично при рестарте
_last_bot_msg: dict[int, int] = {}

MAX_CONTEXT = 10
SESSION_TIMEOUT = 30 * 60  # 30 минут → новый диалог

CHAT_LIMITS = {
    SubscriptionPlan.FREE:    4,    # 75% от 5
    SubscriptionPlan.BASIC:   120,  # 75% от 160
    SubscriptionPlan.PRO:     None,
    SubscriptionPlan.PREMIUM: None,
}


def _log_today_activity(user) -> None:
    today = datetime.now(timezone.utc).date().isoformat()
    user.activity_log = {**dict(user.activity_log or {}), today: user.messages_today}


def _is_cyrillic(text: str) -> bool:
    letters = [c for c in text if c.isalpha()]
    if not letters:
        return False
    cyrillic = sum(1 for c in letters if "Ѐ" <= c <= "ӿ")
    return cyrillic / len(letters) > 0.5


async def _reset_context(user_id: int) -> None:
    await context_store.reset(user_id)


async def _clear_last_keyboard(bot, chat_id: int, user_id: int) -> None:
    msg_id = _last_bot_msg.pop(user_id, None)
    if msg_id is None:
        return
    try:
        await bot.edit_message_reply_markup(chat_id=chat_id, message_id=msg_id, reply_markup=None)
    except TelegramBadRequest:
        pass


async def _update_memory_bg(user_id: int, context: list[dict]) -> None:
    try:
        from db.session import async_session_maker
        from services.memory_service import extract_memory
        async with async_session_maker() as session:
            u = await session.get(User, user_id)
            if u is None:
                return
            u.memory = await extract_memory(context, u.memory or {})
            await session.commit()
    except Exception:
        pass


async def _send_assessment(message: Message, user: User, session: AsyncSession | None = None) -> None:
    context = await context_store.get_context(user.id)
    user_msgs = [m for m in context if m["role"] == "user"]
    if len(user_msgs) < 3:
        return
    use_pro = user.subscription in (SubscriptionPlan.PRO, SubscriptionPlan.PREMIUM)
    await message.bot.send_chat_action(message.chat.id, "typing")
    try:
        result, topics = await assess(context, use_pro=use_pro, native_lang=user.native_lang or "ru")
        await message.answer(f"📊 <b>Оценка сессии</b>\n\n{result}")
        if session is not None:
            if topics:
                merged = list(dict.fromkeys(topics + list(user.weak_topics or [])))[:8]
                user.weak_topics = merged
            level_up = await award_xp(session, user, "assess_session")
            await session.commit()
            if level_up:
                await message.answer(f"🎉 <b>Новый уровень {level_up}!</b>")
    except Exception:
        pass


@router.message(Command("assess"))
async def cmd_assess(message: Message, user: User, session: AsyncSession) -> None:
    context = await context_store.get_context(user.id)
    if len([m for m in context if m["role"] == "user"]) < 3:
        await message.answer("✏️ Напиши ещё хотя бы <b>3 сообщения</b> — тогда смогу дать оценку.")
        return
    await message.answer("⏳ Анализирую переписку...")
    await _send_assessment(message, user, session)


@router.message(Command("newchat"))
async def cmd_newchat(message: Message, user: User, session: AsyncSession) -> None:
    await _send_assessment(message, user, session)
    await _reset_context(user.id)
    await _clear_last_keyboard(message.bot, message.chat.id, user.id)
    await message.answer("🔄 <b>Новый диалог начат.</b>\nИстория очищена.")


@router.message(
    F.text & ~F.text.startswith("/") & ~F.text.in_(MENU_BUTTONS),
    StateFilter(None),
)
async def handle_message(message: Message, user: User, session: AsyncSession) -> None:
    user_id = user.id
    now = time.time()

    events = await process_activity(session, user)
    await log_event(session, user.id, "first_chat")

    await _clear_last_keyboard(message.bot, message.chat.id, user_id)

    # Авто-сброс после паузы
    last = await context_store.get_activity(user_id)
    if last and now - last > SESSION_TIMEOUT:
        await _reset_context(user_id)
        await message.answer("🔄 <b>Новый диалог</b> — прошло больше 30 минут.")

    # Проверка чат-лимита (75% от плана), админ освобождён
    if user_id == ADMIN_ID:
        chat_limit = None
    else:
        chat_limit = CHAT_LIMITS.get(user.subscription)
    if chat_limit is not None and user.messages_today >= chat_limit:
        remaining = (
            settings.FREE_TEXT_LIMIT if user.subscription == SubscriptionPlan.FREE else 160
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

    await context_store.set_activity(user_id, now)
    use_pro = user.subscription in (SubscriptionPlan.PRO, SubscriptionPlan.PREMIUM)

    active_scenario = await context_store.get_scenario(user_id)

    # Русский текст: тема для диалога только вне сценария
    if _is_cyrillic(message.text) and not active_scenario:
        await _reset_context(user_id)
        await _clear_last_keyboard(message.bot, message.chat.id, user_id)
        await message.bot.send_chat_action(message.chat.id, "typing")
        reply = await start_topic(
            topic_ru=message.text,
            level=user.level,
            use_pro=use_pro,
            weak_topics=user.weak_topics or [],
            memory=user.memory or {},
            native_lang=user.native_lang or "ru",
        )
        context = [{"role": "assistant", "content": reply}]
        await context_store.set_context(user_id, context)
        user.messages_today += 1
        user.total_messages += 1
        _log_today_activity(user)
        level_up = await award_xp(session, user, "topic_start")
        if user.total_messages == 2:
            await log_event(session, user.id, "second_chat")
        await session.commit()
        try:
            sent = await message.answer(reply, reply_markup=chat_actions())
        except Exception:
            sent = await message.answer(reply, parse_mode=None, reply_markup=chat_actions())
        _last_bot_msg[user_id] = sent.message_id
        notice = format_activity_notice(events)
        if notice:
            await message.answer(notice)
        await _notify_level_up(message, level_up)
        return

    asyncio.create_task(save_message(user_id, "user", message.text))
    await context_store.set_last_user_msg(user_id, message.text)

    context = await context_store.get_context(user_id)
    is_new_session = len(context) == 0
    context.append({"role": "user", "content": message.text})
    if len(context) > MAX_CONTEXT:
        context.pop(0)

    await message.bot.send_chat_action(message.chat.id, "typing")
    if active_scenario:
        custom_topic = await context_store.get_custom_topic(user_id)
        raw_reply = await scenario_chat(
            context,
            scenario_id=active_scenario,
            level=user.level,
            use_pro=use_pro,
            weak_topics=user.weak_topics or [],
            memory=user.memory or {},
            custom_topic=custom_topic,
        )
    else:
        raw_reply = await chat(
            context,
            level=user.level,
            use_pro=use_pro,
            weak_topics=user.weak_topics or [],
            memory=user.memory or {},
            is_new_session=is_new_session and use_pro,
            native_lang=user.native_lang or "ru",
        )

    clean_reply, metrics = parse_chat_metrics(raw_reply)
    context.append({"role": "assistant", "content": clean_reply})
    await context_store.set_context(user_id, context)

    user.messages_today += 1
    user.total_messages += 1
    _log_today_activity(user)
    level_up, was_farm, xp_earned = await award_chat_xp_scored(session, user, message.text, metrics)
    if user.total_messages == 2:
        await log_event(session, user.id, "second_chat")
    await session.commit()

    user_msg_count = len([m for m in context if m["role"] == "user"])
    if user_msg_count % 5 == 0:
        asyncio.create_task(_update_memory_bg(user.id, list(context)))

    try:
        sent = await message.answer(clean_reply, reply_markup=chat_actions())
    except Exception:
        sent = await message.answer(clean_reply, parse_mode=None, reply_markup=chat_actions())
    _last_bot_msg[user_id] = sent.message_id

    notice = format_activity_notice(events)
    if notice:
        await message.answer(notice)
    if not was_farm and xp_earned >= 25:
        await message.answer(f"⭐ <b>+{xp_earned} XP</b> — отличное сообщение!")
    await _notify_level_up(message, level_up)

    if user.subscription == SubscriptionPlan.FREE and user_id != ADMIN_ID and user.messages_today == 3:
        await message.answer(
            "💡 <b>Хочешь больше?</b>\n\n"
            "На <b>Pro</b> — безлимит сообщений, GPT-5.4-nano и голосовые без ограничений.\n"
            "От <b>250 ₽/мес</b>",
            reply_markup=upsell_nudge_kb(),
        )


async def _answer(call: CallbackQuery, text: str = "", alert: bool = False) -> None:
    try:
        await call.answer(text, show_alert=alert)
    except TelegramBadRequest:
        pass


async def _notify_level_up(target, new_level: str | None) -> None:
    if not new_level:
        return
    try:
        await target.answer(
            f"🎉 <b>Поздравляю — новый уровень {new_level}!</b>\n\n"
            "Ты заработал достаточно XP. Хочешь подтвердить уровень тестом? "
            "Команда /resetlevel"
        )
    except Exception:
        pass


# ── Chat action callbacks ──────────────────────────────────────────────────────

@router.callback_query(F.data == "chat:more")
async def cb_chat_more(call: CallbackQuery) -> None:
    await call.answer()
    await call.message.answer("Дополнительные действия:", reply_markup=chat_more_kb())


@router.callback_query(F.data == "chat:explain")
async def cb_explain(call: CallbackQuery, user: User, session: AsyncSession, state: FSMContext) -> None:
    await state.clear()
    context = await context_store.get_context(user.id)
    if not context:
        await _answer(call, "Начни диалог — напиши что-нибудь по-английски.", alert=True)
        return
    await _answer(call)

    context.append({"role": "user", "content": "Please explain your last response in more detail, simply and clearly. Answer in the same language as before."})
    use_pro = user.subscription in (SubscriptionPlan.PRO, SubscriptionPlan.PREMIUM)

    await call.message.bot.send_chat_action(call.message.chat.id, "typing")
    reply, _ = parse_chat_metrics(await chat(context, level=user.level, use_pro=use_pro, weak_topics=user.weak_topics or [], memory=user.memory or {}))
    context.append({"role": "assistant", "content": reply})
    await context_store.set_context(user.id, context)

    level_up = await award_xp(session, user, "explain")
    await session.commit()

    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except TelegramBadRequest:
        pass

    sent = await call.message.answer(reply, reply_markup=chat_actions())
    _last_bot_msg[user.id] = sent.message_id
    await _notify_level_up(call.message, level_up)


@router.callback_query(F.data == "chat:rephrase")
async def cb_rephrase(call: CallbackQuery, user: User, session: AsyncSession, state: FSMContext) -> None:
    await state.clear()
    context = await context_store.get_context(user.id)
    if not context:
        await _answer(call, "Начни диалог — напиши что-нибудь по-английски.", alert=True)
        return
    await _answer(call)

    context.append({"role": "user", "content": "Please rephrase your last response using different words and sentence structure."})
    use_pro = user.subscription in (SubscriptionPlan.PRO, SubscriptionPlan.PREMIUM)

    await call.message.bot.send_chat_action(call.message.chat.id, "typing")
    reply, _ = parse_chat_metrics(await chat(context, level=user.level, use_pro=use_pro, weak_topics=user.weak_topics or [], memory=user.memory or {}))
    context.append({"role": "assistant", "content": reply})
    await context_store.set_context(user.id, context)

    level_up = await award_xp(session, user, "rephrase")
    await session.commit()

    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except TelegramBadRequest:
        pass

    sent = await call.message.answer(reply, reply_markup=chat_actions())
    _last_bot_msg[user.id] = sent.message_id
    await _notify_level_up(call.message, level_up)


@router.callback_query(F.data == "chat:vocab")
async def cb_vocab(call: CallbackQuery, user: User, session: AsyncSession, state: FSMContext) -> None:
    await state.clear()
    context = await context_store.get_context(user.id)
    last_reply = next((m["content"] for m in reversed(context) if m["role"] == "assistant"), None)
    if not last_reply:
        await _answer(call, "Начни диалог — напиши что-нибудь по-английски.", alert=True)
        return
    await _answer(call)

    await call.message.bot.send_chat_action(call.message.chat.id, "typing")
    words = await extract_words(last_reply, level=user.level, weak_topics=user.weak_topics or [], native_lang=user.native_lang or "ru")

    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except TelegramBadRequest:
        pass

    if not words:
        await call.message.answer("Не удалось извлечь слова. Попробуй ещё раз.", reply_markup=chat_actions())
        return

    saved = await save_words(session, user.id, words)

    level_up = None
    for _ in range(saved):
        result = await award_xp(session, user, "save_word")
        if result:
            level_up = result
    if saved:
        await session.commit()

    lines = []
    for w in words:
        trans = f" [{w['transcription']}]" if w.get("transcription") else ""
        example = f"\n   💬 <i>{w['example']}</i>" if w.get("example") else ""
        lines.append(f"• <b>{w['word']}</b>{trans} — {w['translation']}{example}")

    saved_note = f"\n\n✅ Сохранено в словарь: <b>{saved}</b> новых слов" if saved else ""
    reply_text = "📚 <b>Слова из этого ответа:</b>\n\n" + "\n\n".join(lines) + saved_note

    sent = await call.message.answer(reply_text, reply_markup=chat_actions())
    _last_bot_msg[user.id] = sent.message_id
    await _notify_level_up(call.message, level_up)


@router.callback_query(F.data == "chat:assess")
async def cb_assess(call: CallbackQuery, user: User, session: AsyncSession, state: FSMContext) -> None:
    await state.clear()
    context = await context_store.get_context(user.id)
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
    result, topics = await assess(context, use_pro=use_pro, native_lang=user.native_lang or "ru")
    await call.message.answer(f"📊 <b>Оценка сессии</b>\n\n{result}")
    if topics:
        merged = list(dict.fromkeys(topics + list(user.weak_topics or [])))[:8]
        user.weak_topics = merged
    level_up = await award_xp(session, user, "assess_session")
    await session.commit()
    if level_up:
        await call.message.answer(f"🎉 <b>Новый уровень {level_up}!</b>")


@router.callback_query(F.data == "chat:newchat")
async def cb_newchat(call: CallbackQuery, user: User, session: AsyncSession, state: FSMContext) -> None:
    await state.clear()
    await _answer(call)
    await _send_assessment(call.message, user, session)
    await _reset_context(user.id)
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except TelegramBadRequest:
        pass
    await call.message.answer("🔄 <b>Новый диалог начат.</b>\nИстория очищена.")


async def _purge_messages(bot, chat_id: int, max_message_id: int, scan_window: int = 500) -> int:
    start = max(1, max_message_id - scan_window)
    ids = list(range(start, max_message_id + 1))
    deleted = 0
    for i in range(0, len(ids), 100):
        batch = ids[i:i + 100]
        try:
            await bot.delete_messages(chat_id=chat_id, message_ids=batch)
            deleted += len(batch)
        except Exception:
            for mid in batch:
                try:
                    await bot.delete_message(chat_id=chat_id, message_id=mid)
                    deleted += 1
                except Exception:
                    pass
    return deleted


@router.callback_query(F.data == "chat:clear")
async def cb_clear(call: CallbackQuery, user: User, state: FSMContext) -> None:
    await state.clear()
    await _answer(call, "Чищу чат...")
    chat_id = call.message.chat.id
    max_id = call.message.message_id
    await _reset_context(user.id)
    _last_bot_msg.pop(user.id, None)
    deleted = await _purge_messages(call.message.bot, chat_id, max_id)
    await call.message.bot.send_message(
        chat_id,
        f"🧹 <b>Чат очищен</b>\n\n"
        f"Удалено сообщений: <b>{deleted}</b>\n"
        f"<i>Telegram позволяет удалять только сообщения младше 48 часов.</i>",
    )


@router.message(Command("clear"))
async def cmd_clear(message: Message, user: User) -> None:
    chat_id = message.chat.id
    max_id = message.message_id
    await _reset_context(user.id)
    _last_bot_msg.pop(user.id, None)
    deleted = await _purge_messages(message.bot, chat_id, max_id)
    await message.bot.send_message(
        chat_id,
        f"🧹 <b>Чат очищен</b>\n\nУдалено сообщений: <b>{deleted}</b>",
    )


@router.callback_query(F.data == "chat:clarify")
async def cb_clarify(call: CallbackQuery, user: User, state: FSMContext) -> None:
    last = await context_store.get_last_user_msg(user.id)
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


@router.callback_query(F.data == "chat:translate")
async def cb_translate(call: CallbackQuery, user: User, state: FSMContext) -> None:
    context = await context_store.get_context(user.id)
    last_reply = next((m["content"] for m in reversed(context) if m["role"] == "assistant"), None)
    if not last_reply:
        await _answer(call, "Сначала получи ответ от бота в чате.", alert=True)
        return
    await _answer(call)
    await state.set_state(Chat.waiting_translation)
    await state.update_data(translation_context=last_reply)
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except TelegramBadRequest:
        pass
    await call.message.answer(
        "🔤 <b>Какое слово или фразу перевести?</b>\n\n"
        "<i>Напиши слово или короткую фразу из последнего ответа бота — переведу с учётом контекста.</i>"
    )


@router.message(Chat.waiting_translation, F.text & ~F.text.startswith("/"))
async def handle_translation(
    message: Message,
    user: User,
    session: AsyncSession,
    state: FSMContext,
) -> None:
    data = await state.get_data()
    await state.clear()
    context_text = data.get("translation_context", "")
    use_pro = user.subscription in (SubscriptionPlan.PRO, SubscriptionPlan.PREMIUM)

    await message.bot.send_chat_action(message.chat.id, "typing")
    try:
        reply = await translate_word(
            word=message.text.strip(),
            context_text=context_text,
            level=user.level,
            use_pro=use_pro,
            native_lang=user.native_lang or "ru",
        )
    except Exception:
        await message.answer("Не получилось перевести. Попробуй ещё раз.")
        return

    sent = await message.answer(reply, reply_markup=chat_actions())
    _last_bot_msg[user.id] = sent.message_id


@router.message(Chat.waiting_clarification, F.text & ~F.text.startswith("/"))
async def handle_clarification(
    message: Message,
    user: User,
    session: AsyncSession,
    state: FSMContext,
) -> None:
    await state.clear()
    original = await context_store.get_last_user_msg(user.id)
    use_pro = user.subscription in (SubscriptionPlan.PRO, SubscriptionPlan.PREMIUM)

    await message.bot.send_chat_action(message.chat.id, "typing")
    reply = await clarify_meaning(
        original_attempt=original,
        native_meaning=message.text,
        level=user.level,
        use_pro=use_pro,
        native_lang=user.native_lang or "ru",
    )

    level_up = await award_xp(session, user, "clarify")
    await session.commit()

    sent = await message.answer(reply, reply_markup=chat_actions())
    _last_bot_msg[user.id] = sent.message_id
    await _notify_level_up(message, level_up)
