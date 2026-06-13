from datetime import date, timezone
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from api.auth import get_tg_user
from api.tracking import track
from db.models import User, Word
from db.session import async_session_maker
from services.ai_service import lookup_word
from services.vocab_service import save_words, sm2_update

router = APIRouter(prefix="/vocab", tags=["vocab"])


async def _get_session():
    async with async_session_maker() as s:
        yield s


async def _get_user(tg: dict = Depends(get_tg_user), session: AsyncSession = Depends(_get_session)) -> User:
    user = await session.get(User, tg["id"])
    if not user:
        from fastapi import HTTPException, status
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return user


class WordOut(BaseModel):
    id: int
    word: str
    translation: str
    transcription: str | None = None
    examples: list = []
    interval: int = 1
    ease_factor: float = 2.5
    next_review: datetime | None = None

    model_config = {"from_attributes": True}


class ReviewIn(BaseModel):
    knew: bool


class AddWordIn(BaseModel):
    word: str


@router.get("/due", response_model=list[WordOut])
async def get_due(user: User = Depends(_get_user), session: AsyncSession = Depends(_get_session)):
    now = datetime.now(timezone.utc)
    result = await session.execute(
        select(Word)
        .where(Word.user_id == user.id)
        .where((Word.next_review == None) | (Word.next_review <= now))
        .order_by(Word.next_review.asc().nullsfirst())
        .limit(30)
    )
    return result.scalars().all()


@router.get("", response_model=dict)
async def get_all(page: int = 1, q: str = "", user: User = Depends(_get_user), session: AsyncSession = Depends(_get_session)):
    page_size = 20
    offset = (page - 1) * page_size
    base = select(Word).where(Word.user_id == user.id)
    if q.strip():
        pattern = f"%{q.strip().lower()}%"
        base = base.where(Word.word.ilike(pattern) | Word.translation.ilike(pattern))
    result = await session.execute(
        base.order_by(Word.created_at.desc()).limit(page_size).offset(offset)
    )
    count_q = select(func.count()).select_from(Word).where(Word.user_id == user.id)
    if q.strip():
        count_q = count_q.where(Word.word.ilike(pattern) | Word.translation.ilike(pattern))
    total = (await session.execute(count_q)).scalar() or 0
    words = [WordOut.model_validate(w) for w in result.scalars().all()]
    return {"words": words, "total": total}


@router.get("/stats")
async def stats(user: User = Depends(_get_user), session: AsyncSession = Depends(_get_session)):
    rows = (await session.execute(
        select(Word.interval, Word.repetitions).where(Word.user_id == user.id)
    )).all()
    learned = sum(1 for interval, _ in rows if interval >= 21)
    new = sum(1 for _, reps in rows if reps == 0)
    return {"total": len(rows), "learned": learned, "new": new, "learning": len(rows) - learned - new}


@router.post("", response_model=WordOut)
async def add_word(body: AddWordIn, user: User = Depends(_get_user), session: AsyncSession = Depends(_get_session)):
    word_clean = body.word.strip().lower()
    if not word_clean or len(word_clean) > 100:
        raise HTTPException(status_code=422, detail="Некорректное слово")

    existing = (await session.execute(
        select(Word).where(Word.user_id == user.id, Word.word == word_clean)
    )).scalar_one_or_none()
    if existing:
        raise HTTPException(status_code=409, detail="Это слово уже в словаре")

    info = await lookup_word(word_clean, user.level or "B1", native_lang=user.native_lang or "ru")
    if info.get("error") or not info.get("translation"):
        raise HTTPException(status_code=502, detail="Не удалось перевести слово, попробуй ещё раз")

    await save_words(session, user.id, [info])
    word = (await session.execute(
        select(Word).where(Word.user_id == user.id, Word.word == info.get("word", word_clean).strip().lower())
    )).scalar_one_or_none()
    if not word:
        raise HTTPException(status_code=500, detail="Слово не сохранилось")
    return word


@router.post("/{word_id}/review")
async def review(word_id: int, body: ReviewIn, user: User = Depends(_get_user), session: AsyncSession = Depends(_get_session)):
    word = await session.get(Word, word_id)
    if not word or word.user_id != user.id:
        from fastapi import HTTPException, status
        raise HTTPException(status_code=404)
    sm2_update(word, body.knew)
    await track(user.id, "miniapp_vocab")
    await session.commit()
    return {"ok": True}


@router.delete("/{word_id}")
async def delete(word_id: int, user: User = Depends(_get_user), session: AsyncSession = Depends(_get_session)):
    word = await session.get(Word, word_id)
    if not word or word.user_id != user.id:
        from fastapi import HTTPException, status
        raise HTTPException(status_code=404)
    await session.delete(word)
    await session.commit()
    return {"ok": True}
