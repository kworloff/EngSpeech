from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from db.models import Word

WORDS_PER_PAGE = 6


async def save_words(session: AsyncSession, user_id: int, words: list[dict]) -> int:
    saved = 0
    for w in words:
        word_lower = w.get("word", "").strip().lower()
        if not word_lower:
            continue
        existing = await session.execute(
            select(Word).where(Word.user_id == user_id, Word.word == word_lower)
        )
        if existing.scalar_one_or_none():
            continue
        session.add(Word(
            user_id=user_id,
            word=word_lower,
            translation=w.get("translation", ""),
            transcription=w.get("transcription") or None,
            examples=[w["example"]] if w.get("example") else [],
        ))
        saved += 1
    if saved:
        await session.commit()
    return saved


async def get_word_count(session: AsyncSession, user_id: int) -> int:
    result = await session.execute(
        select(func.count(Word.id)).where(Word.user_id == user_id)
    )
    return result.scalar() or 0


async def get_due_count(session: AsyncSession, user_id: int) -> int:
    now = datetime.now(timezone.utc)
    result = await session.execute(
        select(func.count(Word.id)).where(Word.user_id == user_id, Word.next_review <= now)
    )
    return result.scalar() or 0


async def get_due_word_ids(session: AsyncSession, user_id: int) -> list[int]:
    now = datetime.now(timezone.utc)
    result = await session.execute(
        select(Word.id)
        .where(Word.user_id == user_id, Word.next_review <= now)
        .order_by(Word.next_review)
    )
    return [row[0] for row in result.all()]


async def get_words_page(session: AsyncSession, user_id: int, page: int) -> tuple[list[Word], int]:
    total = (await session.execute(
        select(func.count(Word.id)).where(Word.user_id == user_id)
    )).scalar() or 0
    words = (await session.execute(
        select(Word)
        .where(Word.user_id == user_id)
        .order_by(Word.created_at.desc())
        .offset(page * WORDS_PER_PAGE)
        .limit(WORDS_PER_PAGE)
    )).scalars().all()
    return list(words), total


async def get_word(session: AsyncSession, word_id: int, user_id: int) -> Word | None:
    result = await session.execute(
        select(Word).where(Word.id == word_id, Word.user_id == user_id)
    )
    return result.scalar_one_or_none()


async def delete_word(session: AsyncSession, word_id: int, user_id: int) -> bool:
    word = await get_word(session, word_id, user_id)
    if not word:
        return False
    await session.delete(word)
    await session.commit()
    return True


def sm2_update(word: Word, knew: bool) -> None:
    quality = 5 if knew else 1
    if quality < 3:
        word.repetitions = 0
        word.interval = 1
    else:
        if word.repetitions == 0:
            word.interval = 1
        elif word.repetitions == 1:
            word.interval = 6
        else:
            word.interval = round(word.interval * word.ease_factor)
        word.repetitions += 1
    word.ease_factor = max(1.3, word.ease_factor + 0.1 - (5 - quality) * (0.08 + (5 - quality) * 0.02))
    word.next_review = datetime.now(timezone.utc) + timedelta(days=word.interval)
