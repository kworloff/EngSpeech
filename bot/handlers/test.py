import random

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message
from sqlalchemy.ext.asyncio import AsyncSession

from bot.data.questions import LEVELS, get_question_by_id, get_questions_by_level
from bot.keyboards.main_kb import main_menu
from bot.states.onboarding import LevelTest
from db.models import CefrLevel, User
from services.ai_service import analyze_test
from services.funnel_service import log_event
from services.xp_service import XP_REWARDS, initial_xp_for_level

router = Router()

# Adaptive binary search across the 6 CEFR levels.
# Start at the TOP (C2), each answer narrows [lo, hi] band, midpoint is the
# next probe. Worst case 4 questions for an exact level + 1 confirmation = 5.
START_LEVEL_IDX = len(LEVELS) - 1   # C2
MAX_QUESTIONS   = 8                 # safety cap (band normally collapses in ≤5)
CONFIRM_AT_END  = 1                 # ask 1 extra confirmation at final level

LEVEL_LABELS = {
    "A1": "Начинающий", "A2": "Базовый", "B1": "Средний",
    "B2": "Выше среднего", "C1": "Продвинутый", "C2": "Мастер",
}
OPTION_LETTERS = ["A", "B", "C", "D"]
TYPE_LABELS = {"grammar": "📝 Грамматика", "vocabulary": "💬 Лексика", "reading": "📖 Чтение"}


def _answer_kb(q_id: int, options: list[str]) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(
            text=f"{OPTION_LETTERS[i]}   {opt}",
            callback_data=f"test:ans:{q_id}:{i}"
        )]
        for i, opt in enumerate(options)
    ])


def _next_idx(lo: int, hi: int, current: int, was_correct: bool) -> tuple[int, int, int | None]:
    """
    Advance the binary search after an answer.
    Returns (new_lo, new_hi, next_idx) — next_idx is None if band has collapsed (done).
    """
    if was_correct:
        # User is at LEAST at `current` level
        lo = max(lo, current)
    else:
        # User is BELOW `current` level
        hi = min(hi, current - 1)

    if lo >= hi:
        return lo, hi, None

    # Bisect — bias up so we test the harder side first
    nxt = (lo + hi + 1) // 2
    return lo, hi, nxt


def _pick_question(level_idx: int, asked_ids: list[int]) -> dict | None:
    """Pick a question at level_idx, or nearest neighbour if exhausted."""
    pool = [q for q in get_questions_by_level(LEVELS[level_idx]) if q["id"] not in asked_ids]
    if pool:
        return random.choice(pool)
    for offset in range(1, 6):
        for delta in [offset, -offset]:
            idx = level_idx + delta
            if 0 <= idx < len(LEVELS):
                pool = [q for q in get_questions_by_level(LEVELS[idx]) if q["id"] not in asked_ids]
                if pool:
                    return random.choice(pool)
    return None


async def _send_question(target: CallbackQuery | Message, state: FSMContext) -> None:
    data = await state.get_data()
    q = _pick_question(data["level_idx"], data["asked_ids"])
    if q is None:
        await _finish_test(target, state, None, None)
        return

    asked_ids = data["asked_ids"] + [q["id"]]
    await state.update_data(asked_ids=asked_ids, current_q_id=q["id"])

    q_num = data["q_count"] + 1
    type_label = TYPE_LABELS.get(q["type"], "")
    level_label = f"<i>{LEVELS[data['level_idx']]}</i>"
    parts = [f"❓ <b>Вопрос {q_num}</b>  ·  {type_label}  ·  {level_label}\n"]
    if q.get("text"):
        parts.append(f"<blockquote>{q['text']}</blockquote>\n")
    parts.append(f"<b>{q['question']}</b>")

    msg = target.message if isinstance(target, CallbackQuery) else target
    await msg.answer("\n".join(parts), reply_markup=_answer_kb(q["id"], q["options"]))


def _final_level_from_state(data: dict) -> str:
    """If a level was finalized via binary-search + confirmation, use that.
    Otherwise fall back to: max level user answered correctly (else A1)."""
    finalized = data.get("finalized_level")
    if finalized:
        return finalized
    results = data.get("results", [])
    if not results:
        return "A1"
    levels_correct = [r["level"] for r in results if r["correct"]]
    if not levels_correct:
        return "A1"
    idx = max(LEVELS.index(lv) for lv in levels_correct)
    return LEVELS[idx]


async def _finish_test(
    target: CallbackQuery | Message,
    state: FSMContext,
    user: User | None,
    session: AsyncSession | None,
) -> None:
    data = await state.get_data()
    results: list[dict] = data.get("results", [])
    await state.clear()

    final_level = _final_level_from_state(data)

    if user and session:
        user.level = final_level
        # При прохождении теста ставим XP на стартовый порог уровня + бонус за прохождение
        baseline = initial_xp_for_level(final_level)
        user.xp = max(user.xp, baseline) + XP_REWARDS["test_complete"]
        await log_event(session, user.id, "onboarding_complete")
        await session.commit()

    scores = {lvl: {"correct": 0, "total": 0} for lvl in LEVELS}
    for r in results:
        scores[r["level"]]["total"] += 1
        if r["correct"]:
            scores[r["level"]]["correct"] += 1

    score_lines = []
    for lvl in LEVELS:
        s = scores[lvl]
        if s["total"] == 0:
            continue
        icon = "✅" if s["correct"] / s["total"] >= 0.5 else "❌"
        score_lines.append(f"{icon} {lvl} — {s['correct']}/{s['total']}")

    mistake_lines = []
    for i, r in enumerate(results, 1):
        if not r["correct"]:
            q = get_question_by_id(r["q_id"])
            if q:
                user_opt = q["options"][r["user_answer"]] if r["user_answer"] < len(q["options"]) else "—"
                correct_opt = q["options"][q["correct"]]
                mistake_lines.append(
                    f"\n<b>{i}. {q['question']}</b>\n"
                    f"   ❌ Твой ответ: {user_opt}\n"
                    f"   ✅ Правильно: {correct_opt}\n"
                    f"   💡 {q['explanation']}"
                )

    text = (
        f"🎯 <b>Результат теста</b>\n\n"
        f"Твой уровень: <b>{final_level} · {LEVEL_LABELS.get(final_level, '')}</b>\n\n"
        f"<b>По уровням:</b>\n" + "\n".join(score_lines)
    )
    if mistake_lines:
        text += "\n\n<b>Разбор ошибок:</b>" + "".join(mistake_lines)
    else:
        text += "\n\n✨ <b>Отлично — ошибок нет!</b>"
    text += f"\n\n📌 Уровень <b>{final_level}</b> сохранён в профиль."

    msg = target.message if isinstance(target, CallbackQuery) else target
    await msg.answer(text, reply_markup=main_menu())

    mistakes_for_ai = []
    for r in results:
        if not r["correct"]:
            q = get_question_by_id(r["q_id"])
            if q:
                mistakes_for_ai.append({
                    "question": q["question"],
                    "user_answer": q["options"][r["user_answer"]] if r["user_answer"] < len(q["options"]) else "—",
                    "correct_answer": q["options"][q["correct"]],
                    "type": q["type"],
                    "level": q["level"],
                })

    if mistakes_for_ai:
        try:
            await msg.bot.send_chat_action(msg.chat.id, "typing")
            analysis_text, topics = await analyze_test(final_level, mistakes_for_ai)
            if analysis_text:
                await msg.answer(analysis_text)
            if topics and user and session:
                user.weak_topics = topics
                await session.commit()
        except Exception:
            pass


# ── Handlers ──────────────────────────────────────────────────────────────────

@router.callback_query(F.data == "onboard:take_test")
async def start_test(call: CallbackQuery, state: FSMContext) -> None:
    await call.message.edit_text(
        "🎯 <b>Калибровка уровня</b>\n\n"
        "Адаптивный тест: <b>4–6 вопросов</b>, начинаем с самого сложного (C2).\n"
        "Если ответ верный — следующий вопрос сложнее, если нет — проще.\n"
        "Так за 4-6 шагов находим твой точный уровень от A1 до C2.\n\n"
        "Поехали 👇"
    )
    await state.set_state(LevelTest.in_progress)
    await state.update_data(
        level_idx=START_LEVEL_IDX,
        lo=0,
        hi=len(LEVELS) - 1,
        asked_ids=[],
        results=[],
        q_count=0,
        confirm_left=0,
        finalized_level=None,
    )
    await _send_question(call, state)


@router.callback_query(F.data.startswith("test:ans:"), LevelTest.in_progress)
async def handle_answer(
    call: CallbackQuery,
    state: FSMContext,
    user: User,
    session: AsyncSession,
) -> None:
    await call.answer()
    parts = call.data.split(":")
    q_id, user_answer = int(parts[2]), int(parts[3])

    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except Exception:
        pass

    data = await state.get_data()
    if data.get("current_q_id") != q_id:
        return

    q = get_question_by_id(q_id)
    if not q:
        return

    is_correct = user_answer == q["correct"]
    results: list[dict] = data["results"]
    results.append({"q_id": q_id, "level": q["level"], "correct": is_correct, "user_answer": user_answer})

    q_count       = data["q_count"] + 1
    lo            = data.get("lo", 0)
    hi            = data.get("hi", len(LEVELS) - 1)
    current       = data["level_idx"]
    confirm_left  = data.get("confirm_left", 0)
    finalized     = data.get("finalized_level")

    if confirm_left > 0:
        # Confirmation phase — already collapsed band, just confirming
        confirm_left -= 1
        if not is_correct and finalized is not None and LEVELS.index(finalized) > 0:
            # Got confirmation wrong → drop one level
            finalized = LEVELS[LEVELS.index(finalized) - 1]
        next_idx = LEVELS.index(finalized) if finalized else lo
        await state.update_data(
            level_idx=next_idx, results=results, q_count=q_count,
            lo=lo, hi=hi, confirm_left=confirm_left, finalized_level=finalized,
        )
        if confirm_left <= 0 or q_count >= MAX_QUESTIONS:
            await _finish_test(call, state, user, session)
        else:
            await _send_question(call, state)
        return

    # Binary search phase
    new_lo, new_hi, next_idx = _next_idx(lo, hi, current, is_correct)

    if next_idx is None:
        # Band collapsed → start confirmation phase at `new_lo`
        finalized = LEVELS[new_lo]
        await state.update_data(
            level_idx=new_lo, results=results, q_count=q_count,
            lo=new_lo, hi=new_hi,
            confirm_left=CONFIRM_AT_END, finalized_level=finalized,
        )
        if CONFIRM_AT_END <= 0 or q_count >= MAX_QUESTIONS:
            await _finish_test(call, state, user, session)
        else:
            await _send_question(call, state)
        return

    await state.update_data(
        level_idx=next_idx, results=results, q_count=q_count,
        lo=new_lo, hi=new_hi, confirm_left=0, finalized_level=None,
    )
    if q_count >= MAX_QUESTIONS:
        await _finish_test(call, state, user, session)
    else:
        await _send_question(call, state)


@router.message(Command("resetlevel"))
async def cmd_resetlevel(message: Message, state: FSMContext, user: User, session: AsyncSession) -> None:
    await state.clear()
    user.level = CefrLevel.UNKNOWN
    await session.commit()
    await message.answer(
        "🔄 <b>Уровень сброшен.</b> Начнём калибровку.",
    )
    await state.set_state(LevelTest.in_progress)
    await state.update_data(
        level_idx=START_LEVEL_IDX,
        lo=0,
        hi=len(LEVELS) - 1,
        asked_ids=[],
        results=[],
        q_count=0,
        confirm_left=0,
        finalized_level=None,
    )
    await _send_question(message, state)
