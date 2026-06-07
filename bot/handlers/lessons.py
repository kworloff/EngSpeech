import asyncio
import random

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

from bot.states.onboarding import ContentLesson, Lesson
from db.models import SubscriptionPlan, User
from sqlalchemy import select

from services.ai_service import extract_content_vocab, generate_content_quiz
from services.content_service import fetch_content
from services.funnel_service import log_event
from services.lesson_service import check_lesson_answer, generate_lesson
from services.token_service import TOKEN_COSTS, deduct_tokens
from services.vocab_service import save_words
from services.xp_service import award_xp

router = Router()


_CONTENT_LESSON_COST = TOKEN_COSTS["content_lesson"]


def _menu_kb(weak_topics: list[str], has_history: bool = False) -> InlineKeyboardMarkup:
    buttons = []
    for topic in weak_topics[:6]:
        buttons.append([InlineKeyboardButton(
            text=f"📌 {topic}",
            callback_data=f"lesson:start:{weak_topics.index(topic)}",
        )])
    if not weak_topics:
        buttons.append([InlineKeyboardButton(
            text="🎲 Случайная тема",
            callback_data="lesson:random",
        )])
    else:
        buttons.append([InlineKeyboardButton(
            text="🎲 Случайная из моих слабых",
            callback_data="lesson:random",
            style="primary",
        )])
    if has_history:
        buttons.append([InlineKeyboardButton(
            text="📚 Пройденные темы",
            callback_data="lesson:history",
        )])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def _content_paywall_kb(has_tokens: bool) -> InlineKeyboardMarkup:
    buttons = []
    if has_tokens:
        buttons.append([InlineKeyboardButton(
            text=f"🪙 Потратить {_CONTENT_LESSON_COST} токенов",
            callback_data="lesson:content:tokens",
            style="primary",
        )])
    buttons.append([InlineKeyboardButton(
        text="💎 Обновить тариф",
        callback_data="profile:plans",
    )])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def _content_quiz_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(
            text="📝 Пройти квиз по контенту",
            callback_data="lesson:content:start_quiz",
            style="success",
        )],
        [InlineKeyboardButton(text="📋 К урокам", callback_data="lesson:menu")],
    ])


import re as _re

def _strip_option_prefix(opt: str) -> str:
    """Убирает 'A. ', 'A) ', 'A: ' и подобные префиксы которые AI иногда добавляет."""
    return _re.sub(r'^[A-Da-d][.):\s]\s*', '', opt).strip()


def _choice_kb(options: list[str], correct: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(
            text=f"{chr(65 + i)}  {_strip_option_prefix(opt)}",
            callback_data=f"lesson:choice:{i}:{correct}",
        )]
        for i, opt in enumerate(options)
    ])


def _skip_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="❌ Не знаю, пропустить", callback_data="lesson:skip", style="danger")]
    ])


def _finish_kb(topic: str) -> InlineKeyboardMarkup:
    safe = topic.replace(":", "_")
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="🔄 Пройти снова", callback_data=f"lesson:retry:{safe}"),
            InlineKeyboardButton(text="📋 К темам", callback_data="lesson:menu"),
        ]
    ])


def _real_english_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(
            text="🔗 Урок из своего контента",
            callback_data="lesson:content",
            style="primary",
        )],
        [InlineKeyboardButton(
            text="💼 Mock Interview — собеседование на английском",
            callback_data="interview:open",
        )],
        [InlineKeyboardButton(
            text="⚔️ Дуэль с другом",
            callback_data="duel:open",
        )],
    ])


@router.message(F.text == "🌍 Реальный English")
async def menu_real_english(message: Message, user: User) -> None:
    await message.answer(
        "🌍 <b>Реальный English</b>\n\n"
        "Практика в реальных ситуациях — контент, собеседования, живой язык.\n",
        reply_markup=_real_english_kb(),
    )


@router.message(F.text == "🎯 Уроки")
async def menu_lessons(message: Message, user: User) -> None:
    weak = user.weak_topics or []
    has_history = bool(user.lessons_history)
    if not weak:
        await message.answer(
            "🎯 <b>Уроки</b>\n\n"
            "У тебя пока нет определённых слабых мест.\n"
            "Пройди тест уровня командой /resetlevel — после него подберём персональные уроки.\n\n"
            "А пока — попробуй случайный урок 👇",
            reply_markup=_menu_kb(weak, has_history),
        )
        return

    text = (
        "🎯 <b>Уроки по твоим слабым местам</b>\n\n"
        "Выбери тему — короткое объяснение и 5 заданий с проверкой.\n"
        "За каждое верное упражнение +5 XP, за прохождение +5 XP.\n"
        "Освоение темы (≥80%) — бонус +50 XP.\n"
        "Закроешь тему на ≥80% — она уйдёт из списка слабых.\n\n"
        "<b>Твои темы:</b>"
    )
    await message.answer(text, reply_markup=_menu_kb(weak, has_history))


def _lesson_paywall_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(
            text="💎 Открыть упражнения — Basic / Pro / Premium",
            callback_data="upsell:plans",
            style="primary",
        )],
        [InlineKeyboardButton(text="📋 К темам", callback_data="lesson:menu")],
    ])


async def _start_lesson(target, user: User, session: AsyncSession, state: FSMContext, topic: str) -> None:
    """target = Message or CallbackQuery.message"""
    await target.bot.send_chat_action(target.chat.id, "typing")
    use_pro = user.subscription in (SubscriptionPlan.PRO, SubscriptionPlan.PREMIUM)
    lesson = await generate_lesson(topic, user.level, use_pro=use_pro)
    if not lesson:
        await target.answer("Не получилось сгенерировать урок. Попробуй ещё раз.")
        return

    await log_event(session, user.id, "first_lesson")
    await session.commit()

    is_free = user.subscription == SubscriptionPlan.FREE

    # Теория
    examples = "\n".join(
        f"• <i>{ex['en']}</i>\n  ↳ {ex['ru']}"
        for ex in lesson.get("examples", [])
    )

    if is_free:
        theory_text = (
            f"📖 <b>{topic}</b>\n\n"
            f"{lesson.get('theory', '')}\n\n"
            f"━━━━━━━━━━━━━━━━━━━━\n"
            f"🔒 <b>Дальше — формула, примеры и 5 упражнений</b>\n"
            f"Доступно на тарифах Basic / Pro / Premium."
        )
        await state.clear()  # free users don't go into lesson state
        await target.answer(theory_text, reply_markup=_lesson_paywall_kb())
        await log_event(session, user.id, "paywall_seen")
        await session.commit()
        return

    await state.set_state(Lesson.in_progress)
    await state.update_data(
        topic=topic,
        lesson=lesson,
        idx=0,
        correct=0,
    )

    theory_text = (
        f"📖 <b>{topic}</b>\n\n"
        f"{lesson.get('theory', '')}\n\n"
        f"<b>Формула:</b> <code>{lesson.get('formula', '')}</code>\n\n"
        f"<b>Примеры:</b>\n{examples}\n\n"
        f"<i>Дальше — 5 упражнений. Поехали 👇</i>"
    )
    await target.answer(theory_text)
    await _send_exercise(target, state)


async def _send_exercise(target, state: FSMContext) -> None:
    data = await state.get_data()
    lesson = data["lesson"]
    idx = data["idx"]
    exercises = lesson.get("exercises", [])
    total = len(exercises)

    if idx >= total:
        # Все упражнения пройдены — финал
        return

    ex = exercises[idx]
    ex_type = ex.get("type", "fill")
    prompt = ex.get("prompt", "")
    hint = ex.get("hint", "")

    header = f"✍️ <b>Задание {idx + 1} из {total}</b>"

    if ex_type == "choice":
        options = ex.get("options", [])
        correct = ex.get("correct", 0)
        text = f"{header}\n\n<b>{prompt}</b>"
        if hint:
            text += f"\n\n💡 <i>Подсказка:</i> <tg-spoiler>{hint}</tg-spoiler>"
        await target.answer(text, reply_markup=_choice_kb(options, correct))
    else:
        # fill or translate — ждём текст
        label = "Переведи на английский:" if ex_type == "translate" else "Заполни пропуск:"
        text = (
            f"{header}\n\n"
            f"{label}\n<b>{prompt}</b>\n\n"
            + (f"💡 <i>Подсказка:</i> <tg-spoiler>{hint}</tg-spoiler>\n\n" if hint else "")
            + "<i>Напиши ответ 👇</i>"
        )
        await target.answer(text, reply_markup=_skip_kb())


async def _process_result(
    target,
    state: FSMContext,
    user: User,
    session: AsyncSession,
    correct: bool,
    feedback: str,
    expected: str,
) -> None:
    data = await state.get_data()
    idx = data["idx"]
    correct_count = data["correct"] + (1 if correct else 0)

    if correct:
        level_up = await award_xp(session, user, "lesson_exercise_correct")
        await session.commit()
        result_text = f"✅ <b>Правильно!</b>\n<i>{feedback}</i>" if feedback else "✅ <b>Правильно!</b>"
        if level_up:
            result_text += f"\n\n🎉 Новый уровень {level_up}!"
    else:
        result_text = f"❌ <b>Не угадал</b>\n\nПравильный ответ: <code>{expected}</code>"
        if feedback:
            result_text += f"\n<i>{feedback}</i>"

    await target.answer(result_text)

    await state.update_data(idx=idx + 1, correct=correct_count)

    # Следующее упражнение или финал
    new_data = await state.get_data()
    total = len(new_data["lesson"].get("exercises", []))
    if new_data["idx"] >= total:
        await _finish_lesson(target, state, user, session)
    else:
        await _send_exercise(target, state)


LESSON_REGRESSION_PENALTY = 5  # XP штраф если повтор хуже предыдущего лучшего


async def _finish_lesson(target, state: FSMContext, user: User, session: AsyncSession) -> None:
    from datetime import datetime, timezone

    data = await state.get_data()
    topic = data["topic"]
    total = len(data["lesson"].get("exercises", []))
    correct = data["correct"]
    percent = int(correct / total * 100) if total else 0
    await state.clear()

    # История уроков: лучший результат + кол-во попыток
    history = dict(user.lessons_history or {})
    prev = history.get(topic) or {}
    prev_best = int(prev.get("best_pct", 0))
    attempts = int(prev.get("attempts", 0)) + 1

    history[topic] = {
        "best_pct": max(prev_best, percent),
        "attempts": attempts,
        "last_pct": percent,
        "last_at": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
    }
    user.lessons_history = history

    # Награда за прохождение
    await award_xp(session, user, "lesson_complete")

    # Штраф за регресс (только если уже была попытка ЛУЧШЕ)
    penalty_text = ""
    if attempts > 1 and percent < prev_best:
        user.xp = max(0, user.xp - LESSON_REGRESSION_PENALTY)
        penalty_text = (
            f"\n\n⚠️ <i>Результат ниже предыдущего лучшего ({prev_best}%). "
            f"−{LESSON_REGRESSION_PENALTY} XP.</i>"
        )

    mastered = percent >= 80
    bonus_text = ""
    if mastered:
        await award_xp(session, user, "lesson_mastered")
        # Убираем тему из weak_topics
        weak = list(user.weak_topics or [])
        if topic in weak:
            weak.remove(topic)
            user.weak_topics = weak
        bonus_text = (
            f"\n\n🏆 <b>Тема освоена!</b>\n"
            f"<i>«{topic}» убрана из слабых мест. +50 XP бонус.</i>"
        )
    else:
        bonus_text = "\n\n<i>Сделай ещё подход чтобы освоить тему (нужно ≥80%).</i>"

    await session.commit()

    history_line = (
        f"\nЛучший результат: <b>{history[topic]['best_pct']}%</b>  ·  "
        f"Попыток: <b>{attempts}</b>"
        if attempts > 1 else ""
    )

    await target.answer(
        f"🎓 <b>Урок завершён</b>\n\n"
        f"Тема: <b>{topic}</b>\n"
        f"Результат: <b>{correct} / {total}</b> · {percent}%{history_line}\n"
        f"+5 XP за прохождение"
        + penalty_text
        + bonus_text,
        reply_markup=_finish_kb(topic),
    )


# ── Triggers ──────────────────────────────────────────────────────────────────

@router.callback_query(F.data.startswith("lesson:start:"))
async def cb_start(call: CallbackQuery, user: User, session: AsyncSession, state: FSMContext) -> None:
    try:
        await call.answer()
    except Exception:
        pass
    idx = int(call.data.split(":")[2])
    weak = user.weak_topics or []
    if idx >= len(weak):
        return
    topic = weak[idx]
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except TelegramBadRequest:
        pass
    await _start_lesson(call.message, user, session, state, topic)


def _history_kb(history: dict) -> InlineKeyboardMarkup:
    # Sort by last_at desc
    items = sorted(history.items(), key=lambda kv: kv[1].get("last_at", ""), reverse=True)
    buttons = []
    for topic, data in items[:10]:
        pct = data.get("best_pct", 0)
        emoji = "🏆" if pct >= 80 else ("📘" if pct >= 50 else "📕")
        # Encode topic safely in callback (replace ":")
        safe = topic.replace(":", "_").replace("|", "_")[:50]
        buttons.append([InlineKeyboardButton(
            text=f"{emoji} {topic} — {pct}%",
            callback_data=f"lesson:retake|{safe}",
        )])
    buttons.append([InlineKeyboardButton(text="◀️ Назад", callback_data="lesson:menu")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


@router.callback_query(F.data == "lesson:history")
async def cb_history(call: CallbackQuery, user: User) -> None:
    await call.answer()
    history = user.lessons_history or {}
    if not history:
        await call.message.answer("📚 Ты ещё не прошёл ни одного урока.")
        return

    lines = ["📚 <b>Пройденные темы</b>\n"]
    items = sorted(history.items(), key=lambda kv: kv[1].get("last_at", ""), reverse=True)
    for topic, data in items[:10]:
        pct = data.get("best_pct", 0)
        attempts = data.get("attempts", 1)
        last = data.get("last_at", "")
        emoji = "🏆" if pct >= 80 else ("📘" if pct >= 50 else "📕")
        lines.append(
            f"{emoji} <b>{topic}</b>\n"
            f"   Лучший: <b>{pct}%</b>  ·  Попыток: {attempts}  ·  <i>{last}</i>"
        )
    lines.append("\n<i>Нажми на тему чтобы перепройти. "
                 f"Если результат ниже лучшего — штраф −{LESSON_REGRESSION_PENALTY} XP.</i>")
    try:
        await call.message.edit_text("\n".join(lines), reply_markup=_history_kb(history))
    except TelegramBadRequest:
        await call.message.answer("\n".join(lines), reply_markup=_history_kb(history))


@router.callback_query(F.data.startswith("lesson:retake|"))
async def cb_retake(call: CallbackQuery, user: User, session: AsyncSession, state: FSMContext) -> None:
    await call.answer()
    safe_topic = call.data.split("|", 1)[1]
    # Match against actual history keys (mangling could have collisions, but topic names are short)
    history = user.lessons_history or {}
    topic = next(
        (t for t in history.keys()
         if t.replace(":", "_").replace("|", "_")[:50] == safe_topic),
        None,
    )
    if not topic:
        await call.message.answer("Тема не найдена.")
        return
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except TelegramBadRequest:
        pass
    await _start_lesson(call.message, user, session, state, topic)


@router.callback_query(F.data == "lesson:random")
async def cb_random(call: CallbackQuery, user: User, session: AsyncSession, state: FSMContext) -> None:
    try:
        await call.answer()
    except Exception:
        pass
    weak = user.weak_topics or []
    if weak:
        topic = random.choice(weak)
    else:
        topic = random.choice(["Present Perfect", "Passive Voice", "First Conditional", "Phrasal Verbs"])
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except TelegramBadRequest:
        pass
    await _start_lesson(call.message, user, session, state, topic)


# ── Answer handlers ───────────────────────────────────────────────────────────

@router.callback_query(F.data.startswith("lesson:choice:"), Lesson.in_progress)
async def cb_choice(call: CallbackQuery, user: User, session: AsyncSession, state: FSMContext) -> None:
    try:
        await call.answer()
    except Exception:
        pass
    parts = call.data.split(":")
    chosen, correct_idx = int(parts[2]), int(parts[3])

    data = await state.get_data()
    ex = data["lesson"]["exercises"][data["idx"]]
    options = ex.get("options", [])
    correct = chosen == correct_idx
    expected = options[correct_idx] if correct_idx < len(options) else ""
    feedback = ex.get("hint", "") if not correct else ""

    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except TelegramBadRequest:
        pass

    await _process_result(call.message, state, user, session, correct, feedback, expected)


@router.callback_query(F.data == "lesson:skip", Lesson.in_progress)
async def cb_skip(call: CallbackQuery, user: User, session: AsyncSession, state: FSMContext) -> None:
    try:
        await call.answer()
    except Exception:
        pass
    data = await state.get_data()
    ex = data["lesson"]["exercises"][data["idx"]]
    expected = ex.get("answer", "")
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except TelegramBadRequest:
        pass
    await _process_result(call.message, state, user, session, False, "", expected)


@router.callback_query(F.data.startswith("lesson:retry:"))
async def cb_retry(call: CallbackQuery, user: User, session: AsyncSession, state: FSMContext) -> None:
    try:
        await call.answer()
    except Exception:
        pass
    topic = call.data[len("lesson:retry:"):].replace("_", ":")
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except TelegramBadRequest:
        pass
    await _start_lesson(call.message, user, session, state, topic)


@router.callback_query(F.data == "lesson:menu")
async def cb_lesson_menu(call: CallbackQuery, user: User) -> None:
    try:
        await call.answer()
    except Exception:
        pass
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except TelegramBadRequest:
        pass
    weak = user.weak_topics or []
    has_history = bool(user.lessons_history)
    if not weak:
        await call.message.answer(
            "🎯 <b>Уроки</b>\n\n"
            "Нет слабых тем. Пройди тест /resetlevel или попробуй случайную тему 👇",
            reply_markup=_menu_kb(weak, has_history),
        )
        return
    await call.message.answer(
        "🎯 <b>Твои темы:</b>",
        reply_markup=_menu_kb(weak, has_history),
    )


@router.message(Lesson.in_progress, F.text & ~F.text.startswith("/"))
async def handle_lesson_answer(
    message: Message,
    user: User,
    session: AsyncSession,
    state: FSMContext,
) -> None:
    data = await state.get_data()
    ex = data["lesson"]["exercises"][data["idx"]]
    expected = ex.get("answer", "")
    topic = data["topic"]

    await message.bot.send_chat_action(message.chat.id, "typing")
    correct, feedback = await check_lesson_answer(
        prompt=ex.get("prompt", ""),
        expected=expected,
        user_answer=message.text,
        topic=topic,
    )
    await _process_result(message, state, user, session, correct, feedback, expected)


# ── Content Lesson (8.1) ──────────────────────────────────────────────────────

def _is_pro_or_premium(user: User) -> bool:
    return user.subscription in (SubscriptionPlan.PRO, SubscriptionPlan.PREMIUM)


@router.callback_query(F.data == "lesson:content")
async def cb_content_entry(call: CallbackQuery, user: User, session: AsyncSession, state: FSMContext) -> None:
    try:
        await call.answer()
    except Exception:
        pass
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except TelegramBadRequest:
        pass

    if _is_pro_or_premium(user):
        await state.set_state(ContentLesson.waiting_url)
        await call.message.answer(
            "🔗 <b>Урок из своего контента</b>\n\n"
            "Пришли ссылку на YouTube-видео или статью на английском — "
            "вытащу незнакомые слова и сделаю квиз по содержанию.\n\n"
            "<i>Поддерживается: YouTube, любые статьи на английском</i>"
        )
        return

    has_tokens = user.tokens >= _CONTENT_LESSON_COST
    await call.message.answer(
        f"🔒 <b>Урок из своего контента</b> — функция Pro и Premium.\n\n"
        f"Или потрать <b>{_CONTENT_LESSON_COST} токенов</b> (у тебя: {user.tokens} 🪙)",
        reply_markup=_content_paywall_kb(has_tokens),
    )


@router.callback_query(F.data == "lesson:content:tokens")
async def cb_content_tokens(call: CallbackQuery, user: User, session: AsyncSession, state: FSMContext) -> None:
    try:
        await call.answer()
    except Exception:
        pass

    ok = await deduct_tokens(session, user, "content_lesson")
    if not ok:
        await call.answer(f"Недостаточно токенов. Нужно {_CONTENT_LESSON_COST} 🪙", show_alert=True)
        return
    await session.commit()

    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except TelegramBadRequest:
        pass

    await state.set_state(ContentLesson.waiting_url)
    await call.message.answer(
        "🔗 <b>Урок из своего контента</b>\n\n"
        f"Списано <b>{_CONTENT_LESSON_COST} токенов</b>. Баланс: {user.tokens} 🪙\n\n"
        "Пришли ссылку на YouTube-видео или статью на английском."
    )


async def _process_content_url(
    target: Message,
    url: str,
    user: User,
    session: AsyncSession,
    state: FSMContext,
) -> None:
    """Общая логика обработки URL контента — используется и при первом запросе, и при retry."""
    await state.clear()
    wait_msg = await target.answer("⏳ Загружаю контент...")
    await target.bot.send_chat_action(target.chat.id, "typing")

    text, source_type = await fetch_content(url)
    if not text:
        await wait_msg.delete()
        retry_kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🔄 Попробовать ещё раз", callback_data="lesson:content:retry", style="primary")],
            [InlineKeyboardButton(text="📋 К урокам", callback_data="lesson:menu")],
        ])
        await state.update_data(last_url=url)
        await state.set_state(ContentLesson.waiting_url)
        await target.answer(
            "😕 Не удалось получить текст по этой ссылке.\n\n"
            "Убедись что:\n"
            "• Видео на YouTube имеет английские субтитры\n"
            "• Статья открыта публично\n\n"
            "Или пришли другую ссылку прямо сейчас.",
            reply_markup=retry_kb,
        )
        return

    from db.models import Word
    use_pro = _is_pro_or_premium(user)
    result = await session.execute(select(Word.word).where(Word.user_id == user.id))
    known_words = [row[0] for row in result.all()]

    vocab, quiz = await asyncio.gather(
        extract_content_vocab(text, user.level, known_words, use_pro=use_pro),
        generate_content_quiz(text, user.level, use_pro=use_pro),
    )

    await wait_msg.delete()

    source_label = "YouTube" if source_type == "youtube" else "статьи"

    saved_count = 0
    if vocab:
        saved_count = await save_words(session, user.id, vocab)

    if vocab:
        words_text = "\n".join(
            f"• <b>{w['word']}</b> [{w.get('transcription', '')}] — {w['translation']}"
            for w in vocab
        )
        await target.answer(
            f"📚 <b>Слова из {source_label}</b>\n\n"
            f"{words_text}\n\n"
            f"{'✅ Добавлено в словарь: ' + str(saved_count) if saved_count else '📖 Все слова уже в твоём словаре'}"
        )
    else:
        await target.answer(f"📚 Новых незнакомых слов из {source_label} не найдено.")

    if quiz:
        await state.update_data(content_quiz=quiz, content_source=source_label)
        title = quiz.get("title", "контент")
        await target.answer(
            f"🎯 Готов квиз по теме <b>«{title}»</b> — 5 вопросов на понимание.\n"
            f"Проверим как хорошо ты усвоил материал?",
            reply_markup=_content_quiz_kb(),
        )
    else:
        await target.answer("😕 Не получилось составить квиз по этому контенту.")


@router.message(ContentLesson.waiting_url, F.text & ~F.text.startswith("/"))
async def handle_content_url(
    message: Message,
    user: User,
    session: AsyncSession,
    state: FSMContext,
) -> None:
    url = message.text.strip()
    if not url.startswith("http"):
        await message.answer("Пришли корректную ссылку, начинающуюся с http:// или https://")
        return
    await _process_content_url(message, url, user, session, state)


@router.callback_query(F.data == "lesson:content:retry")
async def cb_content_retry(call: CallbackQuery, user: User, session: AsyncSession, state: FSMContext) -> None:
    try:
        await call.answer()
    except Exception:
        pass
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except TelegramBadRequest:
        pass

    data = await state.get_data()
    last_url = data.get("last_url", "")

    if last_url:
        await _process_content_url(call.message, last_url, user, session, state)
    else:
        await state.set_state(ContentLesson.waiting_url)
        await call.message.answer("Пришли ссылку на YouTube-видео или статью 👇")


@router.callback_query(F.data == "lesson:content:start_quiz")
async def cb_content_start_quiz(
    call: CallbackQuery,
    user: User,
    session: AsyncSession,
    state: FSMContext,
) -> None:
    try:
        await call.answer()
    except Exception:
        pass

    data = await state.get_data()
    quiz = data.get("content_quiz")
    if not quiz:
        await call.answer("Квиз устарел. Загрузи контент снова.", show_alert=True)
        return

    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except TelegramBadRequest:
        pass

    title = quiz.get("title", "контент")
    await state.set_state(Lesson.in_progress)
    await state.update_data(
        topic=title,
        lesson={"exercises": quiz["exercises"]},
        idx=0,
        correct=0,
        is_content_quiz=True,
    )

    await call.message.answer(
        f"🎯 <b>{title}</b>\n\n"
        f"<i>5 вопросов по содержанию. Поехали 👇</i>"
    )
    await _send_exercise(call.message, state)
