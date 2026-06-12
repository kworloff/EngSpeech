import random
from datetime import datetime, timedelta, timezone

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message
from sqlalchemy.ext.asyncio import AsyncSession

from bot.data.questions import LEVELS, get_question_by_id, get_questions_by_level
from bot.keyboards.main_kb import main_menu
from bot.states.onboarding import LevelTest
from db.models import CefrLevel, SubscriptionPlan, User
from services.ai_service import analyze_test
from services.funnel_service import log_event
from services.xp_service import XP_REWARDS, initial_xp_for_level

router = Router()

# ── Adaptive (CAT) calibration ────────────────────────────────────────────────
# Continuous ability score from 1.0 (A1) to 6.0 (C2). After each answer the
# estimate moves by a STEP that shrinks as the test progresses (Bayesian-ish).
# We early-stop when the estimate is stable across several answers, or hit cap.

LEVEL_TO_SCORE = {lvl: i + 1.0 for i, lvl in enumerate(LEVELS)}       # A1=1 .. C2=6
START_ABILITY  = 3.5                # start between B1 and B2
MIN_QUESTIONS  = 10                 # never finish before this many
MAX_QUESTIONS  = 14                 # hard ceiling
STABLE_WINDOW  = 4                  # look at last N changes
STABLE_THRESH  = 0.25               # |sum of last N changes| below this → stable

LEVEL_LABELS = {
    "A1": "Начинающий", "A2": "Базовый", "B1": "Средний",
    "B2": "Выше среднего", "C1": "Продвинутый", "C2": "Мастер",
}
OPTION_LETTERS = ["A", "B", "C", "D"]
TYPE_LABELS = {"grammar": "📝 Грамматика", "vocabulary": "💬 Лексика", "reading": "📖 Чтение"}


def _step_size(q_count: int) -> float:
    """Step decreases as we gather data — first answers move estimate ~0.9 levels,
    later ones ~0.20 levels. Smooth convergence, less bouncing."""
    return max(0.20, 0.90 - q_count * 0.08)


def _next_level_idx(ability: float) -> int:
    """Pick question level nearest to current ability, clamped to 0..5."""
    return max(0, min(len(LEVELS) - 1, int(round(ability)) - 1))


def _ability_to_level(ability: float) -> str:
    """Round ability to nearest CEFR level."""
    idx = max(0, min(len(LEVELS) - 1, int(round(ability)) - 1))
    return LEVELS[idx]


def _is_stable(changes: list[float]) -> bool:
    if len(changes) < STABLE_WINDOW:
        return False
    recent = changes[-STABLE_WINDOW:]
    return abs(sum(recent)) < STABLE_THRESH


def _answer_kb(q_id: int, options: list[str]) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(
            text=f"{OPTION_LETTERS[i]}   {opt}",
            callback_data=f"test:ans:{q_id}:{i}"
        )]
        for i, opt in enumerate(options)
    ])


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
    parts = [f"❓ <b>Вопрос {q_num}</b>  ·  {type_label}\n"]
    if q.get("text"):
        parts.append(f"<blockquote>{q['text']}</blockquote>\n")
    parts.append(f"<b>{q['question']}</b>")

    msg = target.message if isinstance(target, CallbackQuery) else target
    await msg.answer("\n".join(parts), reply_markup=_answer_kb(q["id"], q["options"]))


def _final_level_from_state(data: dict) -> str:
    """Median of the second half of the ability history — robust to last-answer noise."""
    history = data.get("ability_history") or [data.get("ability", START_ABILITY)]
    tail = history[max(1, len(history) // 2):]
    tail_sorted = sorted(tail)
    median = tail_sorted[len(tail_sorted) // 2]
    return _ability_to_level(median)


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

    trial_activated = False
    if user and session:
        user.level = final_level
        # При прохождении теста ставим XP на стартовый порог уровня + бонус за прохождение
        baseline = initial_xp_for_level(final_level)
        user.xp = max(user.xp, baseline) + XP_REWARDS["test_complete"]
        await log_event(session, user.id, "onboarding_complete")
        # Pro trial 3 days for new Free users who haven't used it yet
        if user.subscription == SubscriptionPlan.FREE and not user.trial_used:
            now = datetime.now(timezone.utc)
            user.subscription = SubscriptionPlan.PRO
            user.subscription_until = now + timedelta(days=3)
            user.trial_used = True
            trial_activated = True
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
    lang = getattr(user, "native_lang", None) or "ru"
    await msg.answer(text, reply_markup=main_menu(lang))

    if trial_activated:
        await msg.answer(
            "🚀 <b>Поздравляем! Тебе активирован Pro на 3 дня бесплатно.</b>\n\n"
            "Безлимитный чат · GPT-5.4-nano · Персональная память · Голосовые без лимита\n\n"
            "Попробуй все функции и оцени разницу 🎯"
        )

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
        "Несколько адаптивных вопросов по грамматике, лексике и чтению. "
        "Сложность подстраивается под твои ответы.\n\n"
        "В конце получишь точный уровень от A1 до C2 и разбор ошибок.\n\n"
        "Поехали 👇"
    )
    await state.set_state(LevelTest.in_progress)
    await state.update_data(
        ability=START_ABILITY,
        level_idx=_next_level_idx(START_ABILITY),
        asked_ids=[],
        results=[],
        q_count=0,
        ability_history=[START_ABILITY],
        changes=[],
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

    q_count        = data["q_count"] + 1
    ability        = float(data.get("ability", START_ABILITY))
    q_level_score  = LEVEL_TO_SCORE[q["level"]]

    # Rasch (IRT) update rule — magnitude proportional to "surprise":
    #   P(correct | ability=a, difficulty=d) = 1 / (1 + exp(d - a))
    # Got an easy question wrong → big drop (surprise high)
    # Got a hard question right → big boost
    import math
    p_correct = 1.0 / (1.0 + math.exp(q_level_score - ability))
    step = _step_size(q_count - 1)
    if is_correct:
        # Surprise = 1 - expected probability of correct
        change = step * (1.0 - p_correct) * 2.5
    else:
        # Surprise = expected probability of correct
        change = -step * p_correct * 2.5

    new_ability = max(1.0, min(6.0, ability + change))
    changes = list(data.get("changes", [])) + [new_ability - ability]
    history = list(data.get("ability_history", [])) + [new_ability]

    next_idx = _next_level_idx(new_ability)

    done = False
    if q_count >= MAX_QUESTIONS:
        done = True
    elif q_count >= MIN_QUESTIONS and _is_stable(changes):
        done = True

    await state.update_data(
        ability=new_ability,
        level_idx=next_idx,
        results=results,
        q_count=q_count,
        ability_history=history,
        changes=changes,
    )

    if done:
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
        ability=START_ABILITY,
        level_idx=_next_level_idx(START_ABILITY),
        asked_ids=[],
        results=[],
        q_count=0,
        ability_history=[START_ABILITY],
        changes=[],
    )
    await _send_question(message, state)
