from datetime import datetime, timezone

from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from db.models import Duel

MAX_ACTIVE_DUELS_PER_USER = 3
DUEL_TOKEN_COST = 5
DUEL_EXPIRY_HOURS = 24

POINTS_PER_CORRECT = 100
MAX_SPEED_BONUS = 50
FAST_ANSWER_MS = 3000   # ≤3s → full bonus
SLOW_ANSWER_MS = 15000  # ≥15s → no bonus


def calc_score(answers: list[dict]) -> int:
    """Sum of correct-answer points + speed bonuses."""
    total = 0
    for a in answers:
        if not a.get("correct"):
            continue
        total += POINTS_PER_CORRECT
        t = int(a.get("time_ms", SLOW_ANSWER_MS))
        if t <= FAST_ANSWER_MS:
            total += MAX_SPEED_BONUS
        elif t < SLOW_ANSWER_MS:
            ratio = 1 - (t - FAST_ANSWER_MS) / (SLOW_ANSWER_MS - FAST_ANSWER_MS)
            total += int(MAX_SPEED_BONUS * ratio)
    return total


async def count_active_duels(session: AsyncSession, user_id: int) -> int:
    res = await session.execute(
        select(func.count(Duel.id)).where(
            and_(
                Duel.status.in_(("pending", "in_progress")),
                or_(Duel.challenger_id == user_id, Duel.opponent_id == user_id),
            ),
        )
    )
    return res.scalar_one() or 0


async def create_duel(
    session: AsyncSession,
    challenger_id: int,
    level: str,
    questions: list[dict],
) -> Duel:
    duel = Duel(
        challenger_id=challenger_id,
        level=level,
        questions=questions,
        challenger_answers=[],
        opponent_answers=[],
        status="pending",
    )
    session.add(duel)
    await session.flush()
    return duel


async def get_duel(session: AsyncSession, duel_id: int) -> Duel | None:
    return await session.get(Duel, duel_id)


async def attach_opponent(session: AsyncSession, duel: Duel, opponent_id: int) -> bool:
    """Returns True if opponent successfully attached."""
    if duel.opponent_id is not None:
        return duel.opponent_id == opponent_id
    if duel.challenger_id == opponent_id:
        return False
    if duel.status not in ("pending", "in_progress"):
        return False
    duel.opponent_id = opponent_id
    duel.status = "in_progress"
    await session.flush()
    return True


def is_finished(duel: Duel) -> bool:
    return (
        len(duel.challenger_answers or []) >= len(duel.questions or [])
        and len(duel.opponent_answers or []) >= len(duel.questions or [])
        and duel.opponent_id is not None
    )


async def submit_answer(
    session: AsyncSession,
    duel: Duel,
    user_id: int,
    q_idx: int,
    answer_letter: str,
    time_ms: int,
) -> dict:
    """Record one answer. Returns {correct, total_so_far}."""
    q = duel.questions[q_idx]
    correct = answer_letter.upper() == q["correct"].upper()
    entry = {
        "idx": q_idx,
        "answer": answer_letter.upper(),
        "correct": correct,
        "time_ms": time_ms,
    }

    if user_id == duel.challenger_id:
        answers = list(duel.challenger_answers or [])
        answers.append(entry)
        duel.challenger_answers = answers
        duel.challenger_score = calc_score(answers)
    elif user_id == duel.opponent_id:
        answers = list(duel.opponent_answers or [])
        answers.append(entry)
        duel.opponent_answers = answers
        duel.opponent_score = calc_score(answers)
    else:
        raise ValueError("User not part of duel")

    if is_finished(duel):
        duel.status = "done"
        duel.completed_at = datetime.now(timezone.utc)

    await session.flush()
    return {"correct": correct, "score": calc_score(answers)}


def winner_id(duel: Duel) -> int | None:
    if duel.status != "done":
        return None
    if duel.challenger_score > duel.opponent_score:
        return duel.challenger_id
    if duel.opponent_score > duel.challenger_score:
        return duel.opponent_id
    return None  # draw


async def get_user_stats(session: AsyncSession, user_id: int) -> dict:
    """Returns {wins, losses, draws} from finished duels."""
    res = await session.execute(
        select(Duel).where(
            and_(
                Duel.status == "done",
                or_(Duel.challenger_id == user_id, Duel.opponent_id == user_id),
            ),
        )
    )
    duels = res.scalars().all()
    w = l = d = 0
    for du in duels:
        win = winner_id(du)
        if win is None:
            d += 1
        elif win == user_id:
            w += 1
        else:
            l += 1
    return {"wins": w, "losses": l, "draws": d}
