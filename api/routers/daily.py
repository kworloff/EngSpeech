from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from api.auth import get_tg_user
from api.tracking import track
from db.models import User
from db.session import async_session_maker
from services.checkin_service import evaluate_checkin_answer, generate_checkin_questions
from services.daily_service import daily_quiz, phrase_of_day, word_of_day
from services.xp_service import XP_REWARDS, award_xp

router = APIRouter(prefix="/daily", tags=["daily"])

_cache: dict = {}


async def _get_session():
    async with async_session_maker() as s:
        yield s


async def _get_user(tg: dict = Depends(get_tg_user), session: AsyncSession = Depends(_get_session)) -> User:
    user = await session.get(User, tg["id"])
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user


def _done_key() -> str:
    return f"daily_done_{date.today().isoformat()}"


def _get_done(user: User) -> set:
    return set((user.activity_log or {}).get(_done_key(), []))


def _mark_done(user: User, task: str) -> None:
    key = _done_key()
    log = dict(user.activity_log or {})
    done = set(log.get(key, []))
    done.add(task)
    log[key] = list(done)
    user.activity_log = log


# ── GET /daily ── состояние дня ────────────────────────────────────────────────

@router.get("")
async def get_status(user: User = Depends(_get_user)):
    done = _get_done(user)
    checkin_done = bool(user.checkin_last_date and user.checkin_last_date == date.today())
    return {
        "done": list(done),
        "checkin_done": checkin_done,
        "checkin_topic": user.checkin_topic,
        "checkin_streak": user.checkin_streak or 0,
        "streak": user.streak or 0,
        "level": user.level or "A2",
    }


# ── Слово дня ─────────────────────────────────────────────────────────────────

@router.post("/word")
async def get_word(user: User = Depends(_get_user), session: AsyncSession = Depends(_get_session)):
    done = _get_done(user)
    if "word" in done:
        return {"already_done": True, "xp": 0}

    cache_key = (user.id, "word", date.today().isoformat())
    if cache_key not in _cache:
        _cache[cache_key] = await word_of_day(user.level or "B1", user.weak_topics or [], user.native_lang or "ru")
    w = _cache[cache_key]

    _mark_done(user, "word")
    await track(user.id, "miniapp_daily")
    level_up = await award_xp(session, user, "daily_word")
    await session.commit()

    return {"already_done": False, "xp": XP_REWARDS["daily_word"], "level_up": level_up, **w}


# ── Фраза дня ─────────────────────────────────────────────────────────────────

@router.post("/phrase")
async def get_phrase(user: User = Depends(_get_user), session: AsyncSession = Depends(_get_session)):
    done = _get_done(user)
    if "phrase" in done:
        return {"already_done": True, "xp": 0}

    cache_key = (user.id, "phrase", date.today().isoformat())
    if cache_key not in _cache:
        _cache[cache_key] = await phrase_of_day(user.level or "B1", user.native_lang or "ru")
    p = _cache[cache_key]

    _mark_done(user, "phrase")
    level_up = await award_xp(session, user, "daily_phrase")
    await session.commit()

    return {"already_done": False, "xp": XP_REWARDS["daily_phrase"], "level_up": level_up, **p}


# ── Квиз ─────────────────────────────────────────────────────────────────────

class QuizAnswerIn(BaseModel):
    question_idx: int
    choice_idx: int


@router.post("/quiz/start")
async def quiz_start(user: User = Depends(_get_user)):
    done = _get_done(user)
    if "quiz" in done:
        return {"already_done": True}

    cache_key = (user.id, "quiz", date.today().isoformat())
    if cache_key not in _cache:
        _cache[cache_key] = await daily_quiz(user.level or "B1", user.weak_topics or [], user.native_lang or "ru")

    questions = _cache[cache_key]
    return {
        "already_done": False,
        "questions": [{"q": q["q"], "choices": q["choices"]} for q in questions],
    }


@router.post("/quiz/finish")
async def quiz_finish(
    answers: list[QuizAnswerIn],
    user: User = Depends(_get_user),
    session: AsyncSession = Depends(_get_session),
):
    done = _get_done(user)
    if "quiz" in done:
        return {"already_done": True, "xp": 0, "correct": 0, "total": 0}

    cache_key = (user.id, "quiz", date.today().isoformat())
    questions = _cache.get(cache_key, [])
    if not questions:
        raise HTTPException(status_code=400, detail="Сначала начни квиз")

    results = []
    correct = 0
    for a in answers:
        q = questions[a.question_idx] if a.question_idx < len(questions) else None
        if q:
            is_correct = q["correct"] == a.choice_idx
            if is_correct:
                correct += 1
            results.append({
                "correct": is_correct,
                "right_idx": q["correct"],
                "explanation": q.get("explanation", ""),
            })

    _mark_done(user, "quiz")
    await track(user.id, "miniapp_quiz")
    level_up = await award_xp(session, user, "daily_quiz_complete")
    await session.commit()

    return {
        "already_done": False,
        "correct": correct,
        "total": len(questions),
        "xp": XP_REWARDS["daily_quiz_complete"],
        "level_up": level_up,
        "results": results,
    }


# ── Чек-ин ───────────────────────────────────────────────────────────────────

@router.post("/checkin/start")
async def checkin_start(user: User = Depends(_get_user)):
    if user.checkin_last_date and user.checkin_last_date == date.today():
        return {"already_done": True}

    topic = user.checkin_topic or "General English"
    level = user.level or "B1"

    cache_key = (user.id, "checkin", date.today().isoformat())
    if cache_key not in _cache:
        _cache[cache_key] = await generate_checkin_questions(topic, level)
    questions = _cache[cache_key]

    return {"already_done": False, "topic": topic, "questions": questions}


class CheckinAnswersIn(BaseModel):
    answers: list[str]


@router.post("/checkin/submit")
async def checkin_submit(
    body: CheckinAnswersIn,
    user: User = Depends(_get_user),
    session: AsyncSession = Depends(_get_session),
):
    if user.checkin_last_date and user.checkin_last_date == date.today():
        return {"already_done": True, "xp": 0}

    cache_key = (user.id, "checkin", date.today().isoformat())
    questions = _cache.get(cache_key, [])
    if not questions:
        raise HTTPException(status_code=400, detail="Сначала начни чек-ин")

    feedbacks = []
    for q, answer in zip(questions, body.answers):
        fb = await evaluate_checkin_answer(q, answer, user.level or "B1", native_lang=user.native_lang or "ru")
        feedbacks.append({"question": q, "answer": answer, "feedback": fb})

    user.checkin_last_date = date.today()
    user.checkin_streak = (user.checkin_streak or 0) + 1
    await track(user.id, "miniapp_checkin")
    level_up = await award_xp(session, user, "checkin_complete")
    await session.commit()

    return {
        "already_done": False,
        "xp": XP_REWARDS["checkin_complete"],
        "streak": user.checkin_streak,
        "level_up": level_up,
        "feedbacks": feedbacks,
    }
