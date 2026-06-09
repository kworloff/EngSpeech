"""Курсы: получение секций / курсов, прогресс пользователя, gating."""

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from db.models import LessonCourse, UserCourseProgress

# ── Sections meta ─────────────────────────────────────────────────────────────
SECTIONS: list[dict] = [
    {"slug": "grammar",        "title": "Грамматика",        "emoji": "📘"},
    {"slug": "phrasal",        "title": "Phrasal verbs",     "emoji": "🗣"},
    {"slug": "false_friends",  "title": "False friends",     "emoji": "🪤"},
    {"slug": "pronunciation",  "title": "Произношение",      "emoji": "🎯"},
    {"slug": "slang",          "title": "Сленг и идиомы",    "emoji": "💬"},
]

SECTION_BY_SLUG = {s["slug"]: s for s in SECTIONS}

GATE_THRESHOLD = 70  # средний результат gate-курса для разблокировки следующего


async def get_section_stats(session: AsyncSession) -> dict[str, int]:
    """Возвращает {section_slug: количество активных курсов}."""
    rows = (await session.execute(
        select(LessonCourse.section_slug, LessonCourse.id)
        .where(LessonCourse.is_active.is_(True))
    )).all()
    counts: dict[str, int] = {}
    for slug, _ in rows:
        counts[slug] = counts.get(slug, 0) + 1
    return counts


async def get_courses_for_section(session: AsyncSession, section_slug: str) -> list[LessonCourse]:
    res = await session.execute(
        select(LessonCourse)
        .where(LessonCourse.section_slug == section_slug, LessonCourse.is_active.is_(True))
        .order_by(LessonCourse.order, LessonCourse.id)
    )
    return list(res.scalars().all())


async def get_course(session: AsyncSession, course_id: int) -> LessonCourse | None:
    return await session.get(LessonCourse, course_id)


async def get_progress(session: AsyncSession, user_id: int, course_id: int) -> UserCourseProgress | None:
    res = await session.execute(
        select(UserCourseProgress)
        .where(UserCourseProgress.user_id == user_id,
               UserCourseProgress.course_id == course_id)
    )
    return res.scalar_one_or_none()


async def get_progress_map(
    session: AsyncSession, user_id: int, course_ids: list[int],
) -> dict[int, UserCourseProgress]:
    if not course_ids:
        return {}
    res = await session.execute(
        select(UserCourseProgress)
        .where(UserCourseProgress.user_id == user_id,
               UserCourseProgress.course_id.in_(course_ids))
    )
    return {p.course_id: p for p in res.scalars().all()}


async def ensure_progress(
    session: AsyncSession, user_id: int, course_id: int,
) -> UserCourseProgress:
    p = await get_progress(session, user_id, course_id)
    if p:
        return p
    p = UserCourseProgress(user_id=user_id, course_id=course_id, current_idx=0, scores=[])
    session.add(p)
    await session.flush()
    return p


def avg_score(progress: UserCourseProgress | None) -> int:
    if not progress or not progress.scores:
        return 0
    pcts = [int(s.get("pct", 0)) for s in progress.scores if isinstance(s, dict)]
    return int(sum(pcts) / len(pcts)) if pcts else 0


async def is_unlocked(
    session: AsyncSession, user_id: int, course: LessonCourse,
) -> bool:
    """Курс открыт, если у него нет gate или gate-курс пройден ≥ GATE_THRESHOLD%."""
    if not course.gate_course_id:
        return True
    gate_progress = await get_progress(session, user_id, course.gate_course_id)
    return avg_score(gate_progress) >= GATE_THRESHOLD


async def is_unlocked_with(
    progress_map: dict[int, UserCourseProgress], course: LessonCourse,
) -> bool:
    if not course.gate_course_id:
        return True
    return avg_score(progress_map.get(course.gate_course_id)) >= GATE_THRESHOLD


def progress_bar(done: int, total: int, width: int = 10) -> str:
    if total <= 0:
        return "░" * width
    filled = min(width, int(round(done / total * width)))
    return "█" * filled + "░" * (width - filled)


def medal_for(pct: int) -> str:
    if pct >= 90:
        return "🥇"
    if pct >= 75:
        return "🥈"
    if pct >= 60:
        return "🥉"
    return ""


def final_quiz_score(progress: UserCourseProgress | None) -> int | None:
    """Возвращает % финального квиза, если был сдан, иначе None."""
    if not progress:
        return None
    for s in progress.scores or []:
        if isinstance(s, dict) and s.get("idx") == "final":
            return int(s.get("pct", 0))
    return None


async def record_final_quiz(
    session: AsyncSession, user_id: int, course_id: int, pct: int,
) -> UserCourseProgress:
    progress = await ensure_progress(session, user_id, course_id)
    scores = list(progress.scores or [])
    existing = next((s for s in scores if isinstance(s, dict) and s.get("idx") == "final"), None)
    if existing:
        existing["pct"] = max(int(existing.get("pct", 0)), pct)
    else:
        scores.append({"idx": "final", "pct": pct})
    progress.scores = scores
    return progress


async def record_lesson_result(
    session: AsyncSession, user_id: int, course_id: int, lesson_idx: int, pct: int,
) -> UserCourseProgress:
    """Записывает результат урока в курс и продвигает current_idx если урок пройден на >=70%."""
    progress = await ensure_progress(session, user_id, course_id)
    scores = list(progress.scores or [])
    # Update or append the score for this lesson idx (best result wins)
    existing = next((s for s in scores if isinstance(s, dict) and s.get("idx") == lesson_idx), None)
    if existing:
        existing["pct"] = max(int(existing.get("pct", 0)), pct)
    else:
        scores.append({"idx": lesson_idx, "pct": pct})
    progress.scores = scores

    # Advance to next idx only if this is the current lesson and passed (>=70%)
    if lesson_idx == progress.current_idx and pct >= GATE_THRESHOLD:
        course = await get_course(session, course_id)
        total = len(course.topics or []) if course else 0
        progress.current_idx = min(lesson_idx + 1, total)
        if progress.current_idx >= total > 0 and not progress.completed_at:
            progress.completed_at = datetime.now(timezone.utc)
    return progress
