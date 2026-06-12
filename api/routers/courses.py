import json
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from api.auth import get_tg_user
from api.tracking import track
from db.models import LessonCourse, SubscriptionPlan, User, UserCourseProgress
from db.session import async_session_maker
from services.course_service import (
    SECTIONS,
    avg_score,
    ensure_progress,
    final_quiz_score,
    get_courses_for_section,
    get_progress,
    get_progress_map,
    is_unlocked_with,
    medal_for,
    record_final_quiz,
    record_lesson_result,
)
from services.lesson_service import generate_course_final_quiz, generate_lesson
from services.xp_service import award_xp

router = APIRouter(prefix="/courses", tags=["courses"])

# In-memory lesson/quiz cache: (course_id, lesson_idx) → lesson_dict
_lesson_cache: dict[tuple, dict] = {}
_quiz_cache: dict[int, dict] = {}


async def _get_session():
    async with async_session_maker() as s:
        yield s


async def _get_user(tg: dict = Depends(get_tg_user), session: AsyncSession = Depends(_get_session)) -> User:
    user = await session.get(User, tg["id"])
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user


def _use_pro(user: User) -> bool:
    return user.subscription != SubscriptionPlan.FREE


def _topics(course: LessonCourse) -> list[str]:
    """Parse topics — may be stored as JSON string in DB instead of list."""
    t = course.topics
    if isinstance(t, str):
        try:
            t = json.loads(t)
        except Exception:
            return []
    return t if isinstance(t, list) else []


# ── GET /courses ── список секций с прогрессом ────────────────────────────────

@router.get("")
async def list_sections(
    user: User = Depends(_get_user),
    session: AsyncSession = Depends(_get_session),
):
    courses_all = list((await session.execute(
        select(LessonCourse).where(LessonCourse.is_active.is_(True))
    )).scalars().all())

    course_ids = [c.id for c in courses_all]
    prog_map = await get_progress_map(session, user.id, course_ids)

    result = []
    for sec in SECTIONS:
        slug = sec["slug"]
        sec_courses = [c for c in courses_all if c.section_slug == slug]
        total = len(sec_courses)
        if total == 0:
            continue
        completed = sum(1 for c in sec_courses if prog_map.get(c.id) and prog_map[c.id].completed_at)
        started = sum(1 for c in sec_courses if prog_map.get(c.id) and prog_map[c.id].current_idx > 0)
        result.append({
            "slug": slug,
            "title": sec["title"],
            "emoji": sec["emoji"],
            "total_courses": total,
            "completed_courses": completed,
            "started_courses": started,
            "pct": round(completed / total * 100) if total else 0,
        })
    return result


# ── GET /courses/continue ── последний незавершённый курс ─────────────────────

@router.get("/continue")
async def get_continue(
    user: User = Depends(_get_user),
    session: AsyncSession = Depends(_get_session),
):
    rows = list((await session.execute(
        select(UserCourseProgress, LessonCourse)
        .join(LessonCourse, LessonCourse.id == UserCourseProgress.course_id)
        .where(
            UserCourseProgress.user_id == user.id,
            UserCourseProgress.current_idx > 0,
            UserCourseProgress.completed_at.is_(None),
        )
        .order_by(UserCourseProgress.updated_at.desc())
        .limit(1)
    )).all())

    if not rows:
        return None

    prog, course = rows[0]
    total = len(_topics(course))
    return {
        "course_id": course.id,
        "course_title": course.title,
        "section_slug": course.section_slug,
        "level": course.level,
        "current_lesson": prog.current_idx,
        "total_lessons": total,
        "pct": round(prog.current_idx / total * 100) if total else 0,
    }


# ── GET /courses/section/{slug} ── курсы в секции ────────────────────────────

@router.get("/section/{slug}")
async def get_section(
    slug: str,
    user: User = Depends(_get_user),
    session: AsyncSession = Depends(_get_session),
):
    courses = await get_courses_for_section(session, slug)
    if not courses:
        raise HTTPException(status_code=404, detail="Section not found")

    course_ids = [c.id for c in courses]
    prog_map = await get_progress_map(session, user.id, course_ids)

    result = []
    for c in courses:
        prog = prog_map.get(c.id)
        unlocked = await is_unlocked_with(prog_map, c)
        total = len(_topics(c))
        done_count = len([s for s in (prog.scores or []) if isinstance(s, dict) and s.get("idx") != "final"]) if prog else 0
        fq = final_quiz_score(prog)
        result.append({
            "id": c.id,
            "title": c.title,
            "description": c.description,
            "level": c.level,
            "total_lessons": total,
            "current_idx": prog.current_idx if prog else 0,
            "done_lessons": min(done_count, total),
            "completed": bool(prog and prog.completed_at),
            "unlocked": unlocked,
            "avg_score": avg_score(prog),
            "final_quiz_score": fq,
            "medal": medal_for(fq) if fq else "",
        })
    return result


# ── GET /courses/{course_id} ── детали курса ─────────────────────────────────

@router.get("/{course_id}")
async def get_course(
    course_id: int,
    user: User = Depends(_get_user),
    session: AsyncSession = Depends(_get_session),
):
    course = await session.get(LessonCourse, course_id)
    if not course or not course.is_active:
        raise HTTPException(status_code=404, detail="Course not found")

    prog = await get_progress(session, user.id, course_id)
    scores_by_idx: dict = {}
    if prog:
        for s in (prog.scores or []):
            if isinstance(s, dict) and s.get("idx") != "final":
                scores_by_idx[int(s["idx"])] = int(s.get("pct", 0))

    current_idx = prog.current_idx if prog else 0
    fq = final_quiz_score(prog)

    lessons = []
    for i, topic in enumerate(_topics(course)):
        if i < current_idx:
            status = "done"
        elif i == current_idx:
            status = "current"
        else:
            status = "locked"
        lessons.append({
            "idx": i,
            "topic": topic,
            "status": status,
            "score": scores_by_idx.get(i),
        })

    return {
        "id": course.id,
        "title": course.title,
        "description": course.description,
        "level": course.level,
        "section_slug": course.section_slug,
        "lessons": lessons,
        "current_idx": current_idx,
        "completed": bool(prog and prog.completed_at),
        "final_quiz_score": fq,
        "medal": medal_for(fq) if fq else "",
        "all_lessons_done": current_idx >= len(_topics(course)) and len(_topics(course)) > 0,
    }


# ── GET /courses/{course_id}/lesson/{lesson_idx} ── генерация/кэш урока ──────

@router.get("/{course_id}/lesson/{lesson_idx}")
async def get_lesson(
    course_id: int,
    lesson_idx: int,
    user: User = Depends(_get_user),
    session: AsyncSession = Depends(_get_session),
):
    course = await session.get(LessonCourse, course_id)
    if not course:
        raise HTTPException(status_code=404, detail="Course not found")
    topics = _topics(course)
    if lesson_idx < 0 or lesson_idx >= len(topics):
        raise HTTPException(status_code=404, detail="Lesson not found")

    # Check access — can only do current or already-done lesson
    prog = await get_progress(session, user.id, course_id)
    current_idx = prog.current_idx if prog else 0
    if lesson_idx > current_idx:
        raise HTTPException(status_code=403, detail="Lesson locked")

    lang = user.native_lang or "ru"
    cache_key = (course_id, lesson_idx, lang)
    if cache_key not in _lesson_cache:
        topic = topics[lesson_idx]
        lesson = await generate_lesson(topic, course.level, use_pro=_use_pro(user), native_lang=lang)
        if not lesson:
            raise HTTPException(status_code=503, detail="Failed to generate lesson")
        _lesson_cache[cache_key] = lesson

    return {
        "topic": topics[lesson_idx],
        "lesson_idx": lesson_idx,
        "total_lessons": len(topics),
        **_lesson_cache[cache_key],
    }


# ── POST /courses/{course_id}/lesson/{lesson_idx}/finish ─────────────────────

class LessonFinishIn(BaseModel):
    correct: int
    total: int


@router.post("/{course_id}/lesson/{lesson_idx}/finish")
async def finish_lesson(
    course_id: int,
    lesson_idx: int,
    body: LessonFinishIn,
    user: User = Depends(_get_user),
    session: AsyncSession = Depends(_get_session),
):
    course = await session.get(LessonCourse, course_id)
    if not course:
        raise HTTPException(status_code=404, detail="Course not found")

    pct = round(body.correct / body.total * 100) if body.total else 0
    await record_lesson_result(session, user.id, course_id, lesson_idx, pct)

    xp = 0
    if pct >= 90:
        xp = 10
    elif pct >= 70:
        xp = 5
    if xp:
        await award_xp(session, user, xp, reason="lesson")
    await track(user.id, "miniapp_courses")
    await session.commit()
    return {"pct": pct, "xp": xp, "passed": pct >= 70}


# ── GET /courses/{course_id}/final-quiz ──────────────────────────────────────

@router.get("/{course_id}/final-quiz")
async def get_final_quiz(
    course_id: int,
    user: User = Depends(_get_user),
    session: AsyncSession = Depends(_get_session),
):
    course = await session.get(LessonCourse, course_id)
    if not course:
        raise HTTPException(status_code=404, detail="Course not found")

    prog = await get_progress(session, user.id, course_id)
    total_topics = len(_topics(course))
    if not prog or prog.current_idx < total_topics:
        raise HTTPException(status_code=403, detail="Complete all lessons first")

    lang = user.native_lang or "ru"
    quiz_key = (course_id, lang)
    if quiz_key not in _quiz_cache:
        quiz = await generate_course_final_quiz(
            course.title, _topics(course), course.level, use_pro=_use_pro(user), native_lang=lang,
        )
        if not quiz:
            raise HTTPException(status_code=503, detail="Failed to generate quiz")
        _quiz_cache[quiz_key] = quiz

    return _quiz_cache[quiz_key]


# ── POST /courses/{course_id}/final-quiz/finish ───────────────────────────────

class QuizFinishIn(BaseModel):
    correct: int
    total: int


@router.post("/{course_id}/final-quiz/finish")
async def finish_final_quiz(
    course_id: int,
    body: QuizFinishIn,
    user: User = Depends(_get_user),
    session: AsyncSession = Depends(_get_session),
):
    pct = round(body.correct / body.total * 100) if body.total else 0
    prog = await record_final_quiz(session, user.id, course_id, pct)

    xp = 0
    if pct >= 90:
        xp = 25
    elif pct >= 70:
        xp = 15
    if xp:
        await award_xp(session, user, xp, reason="final_quiz")
    await track(user.id, "miniapp_courses")
    await session.commit()
    return {
        "pct": pct,
        "xp": xp,
        "medal": medal_for(pct),
        "passed": pct >= 70,
    }
