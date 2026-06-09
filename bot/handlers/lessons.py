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
from services.course_service import (
    GATE_THRESHOLD,
    SECTIONS,
    SECTION_BY_SLUG,
    avg_score,
    ensure_progress,
    final_quiz_score,
    get_course,
    get_courses_for_section,
    get_progress,
    get_progress_map,
    get_section_stats,
    is_unlocked_with,
    medal_for,
    progress_bar,
    record_final_quiz,
    record_lesson_result,
)
from services.funnel_service import log_event
from services.lesson_service import check_lesson_answer, generate_course_final_quiz, generate_lesson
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


def _sections_kb(stats: dict[str, int]) -> InlineKeyboardMarkup:
    buttons = []
    for s in SECTIONS:
        count = stats.get(s["slug"], 0)
        if count == 0:
            continue
        suffix = f"  ·  {count} {_pluralize_courses(count)}"
        buttons.append([InlineKeyboardButton(
            text=f"{s['emoji']} {s['title']}{suffix}",
            callback_data=f"lesson:section:{s['slug']}",
        )])
    buttons.append([InlineKeyboardButton(
        text="🎓 По моим слабым местам",
        callback_data="lesson:weak",
    )])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def _pluralize_courses(n: int) -> str:
    if 11 <= n % 100 <= 14:
        return "курсов"
    last = n % 10
    if last == 1:
        return "курс"
    if 2 <= last <= 4:
        return "курса"
    return "курсов"


async def _render_sections(target, user: User, session: AsyncSession) -> None:
    stats = await get_section_stats(session)
    streak = int(getattr(user, "streak", 0) or 0)
    streak_line = f"\n\n🔥 <i>Твой стрик: {streak} {'день' if streak == 1 else 'дня' if 2 <= streak % 10 <= 4 and not (11 <= streak % 100 <= 14) else 'дней'}</i>" if streak else ""
    text = (
        "📚 <b>Разделы уроков</b>\n"
        "━━━━━━━━━━━━━━━━━\n\n"
        "Структурированные курсы — теория, упражнения, прогресс.\n"
        "Выбери раздел 👇" + streak_line
    )
    await target.answer(text, reply_markup=_sections_kb(stats))


@router.message(F.text == "🎯 Уроки")
async def menu_lessons(message: Message, user: User, session: AsyncSession) -> None:
    await _render_sections(message, user, session)


@router.callback_query(F.data == "lesson:sections")
async def cb_lesson_sections(call: CallbackQuery, user: User, session: AsyncSession) -> None:
    try:
        await call.answer()
    except Exception:
        pass
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except TelegramBadRequest:
        pass
    await _render_sections(call.message, user, session)


# ── Раздел → список курсов с прогрессом ──────────────────────────────────────

_STATUS_DONE     = "🟢"
_STATUS_PROGRESS = "🟡"
_STATUS_NEXT     = "🔥"
_STATUS_LOCKED   = "🔒"


def _course_status(progress, total: int, unlocked: bool) -> str:
    if not unlocked:
        return _STATUS_LOCKED
    if progress and progress.completed_at:
        return _STATUS_DONE
    if progress and progress.current_idx > 0:
        return _STATUS_PROGRESS
    return _STATUS_NEXT


def _section_kb(courses, progress_map, user_unlock_map) -> InlineKeyboardMarkup:
    buttons = []
    for c in courses:
        unlocked = user_unlock_map.get(c.id, False)
        if not unlocked:
            buttons.append([InlineKeyboardButton(
                text=f"🔒 {c.level} · {c.title}",
                callback_data=f"lesson:locked:{c.id}",
            )])
            continue
        p = progress_map.get(c.id)
        total = len(c.topics or [])
        done = p.current_idx if p else 0
        status = _course_status(p, total, True)
        buttons.append([InlineKeyboardButton(
            text=f"{status} {c.level} · {c.title}  {done}/{total}",
            callback_data=f"lesson:course:{c.id}",
        )])
    buttons.append([InlineKeyboardButton(text="◀️ Назад", callback_data="lesson:sections")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


@router.callback_query(F.data.startswith("lesson:section:"))
async def cb_lesson_section(call: CallbackQuery, user: User, session: AsyncSession) -> None:
    try:
        await call.answer()
    except Exception:
        pass
    slug = call.data.split(":")[2]
    section = SECTION_BY_SLUG.get(slug)
    if not section:
        return
    courses = await get_courses_for_section(session, slug)
    progress_map = await get_progress_map(session, user.id, [c.id for c in courses])
    unlock_map = {c.id: await is_unlocked_with(progress_map, c) for c in courses}

    lines = [
        f"{section['emoji']} <b>{section['title'].upper()}</b>",
        "━━━━━━━━━━━━━━━━━",
        "",
    ]
    for c in courses:
        unlocked = unlock_map[c.id]
        p = progress_map.get(c.id)
        total = len(c.topics or [])
        done = p.current_idx if p else 0
        status = _course_status(p, total, unlocked)
        bar = progress_bar(done, total)
        # Medal: prefer final quiz score, fall back to average lesson score
        fq = final_quiz_score(p)
        medal = medal_for(fq) if fq is not None else (
            medal_for(avg_score(p)) if p and p.completed_at else ""
        )

        if not unlocked:
            gate = await get_course(session, c.gate_course_id) if c.gate_course_id else None
            gate_title = gate.title if gate else "предыдущий курс"
            lines.append(
                f"{_STATUS_LOCKED} <b>{c.level} · {c.title}</b>\n"
                f"   <i>откроется на {GATE_THRESHOLD}% курса «{gate_title}»</i>\n"
            )
            continue

        meta = "пройден" if (p and p.completed_at) else (
            "в процессе" if done > 0 else "следующий"
        )
        lines.append(
            f"{status} <b>{c.level} · {c.title}</b>  {medal}\n"
            f"   <code>{bar}</code>  {done}/{total} · <i>{meta}</i>\n"
        )

    try:
        await call.message.edit_text("\n".join(lines), reply_markup=_section_kb(courses, progress_map, unlock_map))
    except TelegramBadRequest:
        await call.message.answer("\n".join(lines), reply_markup=_section_kb(courses, progress_map, unlock_map))


@router.callback_query(F.data.startswith("lesson:locked:"))
async def cb_locked(call: CallbackQuery) -> None:
    await call.answer("Этот курс пока заблокирован — пройди предыдущий ≥70%.", show_alert=True)


# ── Курс → список уроков + кнопка начала ─────────────────────────────────────

def _course_kb(course, progress) -> InlineKeyboardMarkup:
    total = len(course.topics or [])
    cur = progress.current_idx if progress else 0
    fq = final_quiz_score(progress)
    buttons = []
    if cur < total:
        label = "▶️ Начать урок" if cur == 0 else "▶️ Продолжить"
        buttons.append([InlineKeyboardButton(
            text=f"{label}  ({cur + 1}/{total})",
            callback_data=f"lesson:course_next:{course.id}",
        )])
    else:
        if fq is None:
            buttons.append([InlineKeyboardButton(
                text="🎯 Финальный квиз — 10 вопросов",
                callback_data=f"lesson:course_quiz:{course.id}",
            )])
        else:
            buttons.append([InlineKeyboardButton(
                text=f"🔁 Перепройти финальный квиз  ({fq}%)",
                callback_data=f"lesson:course_quiz:{course.id}",
            )])
        buttons.append([InlineKeyboardButton(
            text="🔄 Пройти курс ещё раз",
            callback_data=f"lesson:course_restart:{course.id}",
        )])
    buttons.append([InlineKeyboardButton(
        text="◀️ К курсам",
        callback_data=f"lesson:section:{course.section_slug}",
    )])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


@router.callback_query(F.data.startswith("lesson:course:"))
async def cb_course(call: CallbackQuery, user: User, session: AsyncSession) -> None:
    try:
        await call.answer()
    except Exception:
        pass
    cid = int(call.data.split(":")[2])
    course = await get_course(session, cid)
    if not course:
        return
    progress = await get_progress(session, user.id, cid)
    cur = progress.current_idx if progress else 0
    topics = course.topics or []
    total = len(topics)
    scores = {s.get("idx"): int(s.get("pct", 0)) for s in (progress.scores or [])} if progress else {}

    bar = progress_bar(cur, total, width=10)
    section = SECTION_BY_SLUG.get(course.section_slug, {})
    head_emoji = section.get("emoji", "📘")

    lines = [
        f"{head_emoji} <b>{course.level} · {course.title.upper()}</b>",
        "━━━━━━━━━━━━━━━━━",
        f"<code>{bar}</code>  {cur}/{total}",
        "",
        f"<i>{course.description}</i>" if course.description else "",
        "",
    ]
    for i, topic in enumerate(topics):
        if i < cur:
            pct = scores.get(i, 0)
            badge = "✅" + (f"  <i>{pct}%</i>" if pct else "")
            lines.append(f"{badge}  {i + 1}. {topic}")
        elif i == cur:
            lines.append(f"{_STATUS_NEXT}  <b>{i + 1}. {topic}</b>  ← ты тут")
        else:
            lines.append(f"{_STATUS_LOCKED}  <i>{i + 1}. {topic}</i>")
    if cur >= total:
        lines.append("")
        lines.append("🎓 <b>Курс пройден!</b>")
        fq = final_quiz_score(progress)
        if fq is None:
            lines.append("🎯 <i>Доступен финальный квиз на 10 вопросов</i>")
        else:
            lines.append(f"🎯 Финальный квиз: <b>{fq}%</b> {medal_for(fq)}")

    try:
        await call.message.edit_text("\n".join(l for l in lines if l != ""), reply_markup=_course_kb(course, progress))
    except TelegramBadRequest:
        await call.message.answer("\n".join(l for l in lines if l != ""), reply_markup=_course_kb(course, progress))


@router.callback_query(F.data.startswith("lesson:course_next:"))
async def cb_course_next(call: CallbackQuery, user: User, session: AsyncSession, state: FSMContext) -> None:
    try:
        await call.answer()
    except Exception:
        pass
    cid = int(call.data.split(":")[2])
    course = await get_course(session, cid)
    if not course:
        return
    progress = await ensure_progress(session, user.id, cid)
    topics = course.topics or []
    if progress.current_idx >= len(topics):
        await call.message.answer("🎓 Этот курс уже пройден. Начни заново или выбери другой.")
        return
    topic = topics[progress.current_idx]
    # Save course context in FSM so _finish_lesson can advance progress
    await state.update_data(course_id=cid, course_lesson_idx=progress.current_idx)
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except TelegramBadRequest:
        pass
    await session.commit()
    await _start_lesson(call.message, user, session, state, topic)


@router.callback_query(F.data.startswith("lesson:course_quiz:"))
async def cb_course_quiz(call: CallbackQuery, user: User, session: AsyncSession, state: FSMContext) -> None:
    try:
        await call.answer()
    except Exception:
        pass
    cid = int(call.data.split(":")[2])
    course = await get_course(session, cid)
    if not course:
        return
    progress = await get_progress(session, user.id, cid)
    total = len(course.topics or [])
    if not progress or progress.current_idx < total:
        await call.answer("Сначала пройди все уроки курса.", show_alert=True)
        return

    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except TelegramBadRequest:
        pass
    await call.message.bot.send_chat_action(call.message.chat.id, "typing")

    use_pro = user.subscription in (SubscriptionPlan.PRO, SubscriptionPlan.PREMIUM)
    quiz = await generate_course_final_quiz(course.title, course.topics or [], user.level, use_pro=use_pro)
    if not quiz:
        await call.message.answer("Не получилось собрать квиз. Попробуй ещё раз.")
        return

    await state.set_state(Lesson.in_progress)
    await state.update_data(
        topic=f"Финальный квиз: {course.title}",
        lesson={"exercises": quiz["exercises"]},
        idx=0,
        correct=0,
        course_id=cid,
        course_final_quiz=True,
    )

    section = SECTION_BY_SLUG.get(course.section_slug, {})
    emoji = section.get("emoji", "📘")
    n = len(quiz["exercises"])
    await call.message.answer(
        f"🎯 <b>Финальный квиз — {course.title.upper()}</b>\n"
        f"━━━━━━━━━━━━━━━━━\n\n"
        f"{emoji} {n} вопросов по всем темам курса.\n"
        f"≥80% — золотая медаль 🥇\n\n"
        f"<i>Поехали 👇</i>"
    )
    await _send_exercise(call.message, state)


@router.callback_query(F.data.startswith("lesson:course_restart:"))
async def cb_course_restart(call: CallbackQuery, user: User, session: AsyncSession, state: FSMContext) -> None:
    try:
        await call.answer()
    except Exception:
        pass
    cid = int(call.data.split(":")[2])
    progress = await get_progress(session, user.id, cid)
    if progress:
        progress.current_idx = 0
        progress.completed_at = None
        await session.commit()
    # Re-render the course
    call.data = f"lesson:course:{cid}"
    await cb_course(call, user, session)


# ── Старое меню weak-topics — переоткрываем как раздел ───────────────────────

@router.callback_query(F.data == "lesson:weak")
async def cb_lesson_weak(call: CallbackQuery, user: User) -> None:
    try:
        await call.answer()
    except Exception:
        pass
    weak = user.weak_topics or []
    has_history = bool(user.lessons_history)
    if not weak:
        await call.message.answer(
            "🎓 <b>По моим слабым местам</b>\n\n"
            "У тебя пока нет определённых слабых мест.\n"
            "Пройди тест уровня командой /resetlevel — после него подберём персональные уроки.\n\n"
            "А пока — попробуй случайный урок 👇",
            reply_markup=_menu_kb(weak, has_history),
        )
        return
    text = (
        "🎓 <b>По моим слабым местам</b>\n\n"
        "Выбери тему — короткое объяснение и 5 заданий с проверкой.\n"
        "Закроешь тему на ≥80% — она уйдёт из списка слабых.\n\n"
        "<b>Твои темы:</b>"
    )
    await call.message.answer(text, reply_markup=_menu_kb(weak, has_history))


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
    course_id = data.get("course_id")
    course_lesson_idx = data.get("course_lesson_idx")
    is_course_final = bool(data.get("course_final_quiz"))
    await state.clear()

    # ── Финальный квиз курса — отдельный финиш с медалью ──
    if is_course_final and course_id is not None:
        progress = await record_final_quiz(session, user.id, int(course_id), percent)
        course = await get_course(session, int(course_id))
        await award_xp(session, user, "lesson_complete")
        if percent >= 80:
            await award_xp(session, user, "lesson_mastered")
        await session.commit()
        medal = medal_for(percent)
        result_line = "🏆 <b>Курс отжат на максимум!</b>" if percent >= 80 else \
                      ("👍 <b>Хороший результат</b>" if percent >= 60 else "📚 <i>Можешь лучше — попробуй ещё раз.</i>")
        await target.answer(
            f"🎯 <b>Финальный квиз завершён</b>\n"
            f"━━━━━━━━━━━━━━━━━\n\n"
            f"Курс: <b>{course.title if course else ''}</b>\n"
            f"Результат: <b>{correct} / {total}</b> · {percent}% {medal}\n\n"
            f"{result_line}",
            reply_markup=_course_finish_kb(int(course_id)),
        )
        return

    # Advance course progress (if this lesson was launched from a structured course)
    course_complete_text = ""
    if course_id is not None and course_lesson_idx is not None:
        progress = await record_lesson_result(
            session, user.id, int(course_id), int(course_lesson_idx), percent,
        )
        course = await get_course(session, int(course_id))
        if course:
            total_in_course = len(course.topics or [])
            if percent >= GATE_THRESHOLD:
                if progress.completed_at and progress.current_idx >= total_in_course:
                    avg = avg_score(progress)
                    medal = medal_for(avg)
                    course_complete_text = (
                        f"\n\n🎓 <b>Курс «{course.title}» пройден!</b> {medal}\n"
                        f"Средний результат: <b>{avg}%</b>"
                    )
                else:
                    course_complete_text = (
                        f"\n\n📘 <i>Курс «{course.title}»: "
                        f"{progress.current_idx}/{total_in_course}</i>"
                    )
            else:
                course_complete_text = (
                    f"\n\n📘 <i>В курсе «{course.title}» урок не зачтён "
                    f"(нужно ≥{GATE_THRESHOLD}%) — попробуй снова.</i>"
                )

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

    finish_kb = _course_finish_kb(int(course_id)) if course_id is not None else _finish_kb(topic)
    await target.answer(
        f"🎓 <b>Урок завершён</b>\n\n"
        f"Тема: <b>{topic}</b>\n"
        f"Результат: <b>{correct} / {total}</b> · {percent}%{history_line}\n"
        f"+5 XP за прохождение"
        + penalty_text
        + bonus_text
        + course_complete_text,
        reply_markup=finish_kb,
    )


def _course_finish_kb(course_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="▶️ К курсу", callback_data=f"lesson:course:{course_id}")],
        [InlineKeyboardButton(text="📚 К разделам", callback_data="lesson:sections")],
    ])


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
