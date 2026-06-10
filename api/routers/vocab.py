from datetime import date, timezone
from datetime import datetime

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from api.auth import get_tg_user
from db.models import User, Word
from db.session import async_session_maker
from services.vocab_service import sm2_update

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
async def get_all(page: int = 1, user: User = Depends(_get_user), session: AsyncSession = Depends(_get_session)):
    page_size = 20
    offset = (page - 1) * page_size
    result = await session.execute(
        select(Word).where(Word.user_id == user.id).order_by(Word.created_at.desc()).limit(page_size).offset(offset)
    )
    from sqlalchemy import func
    count_result = await session.execute(
        select(func.count()).select_from(Word).where(Word.user_id == user.id)
    )
    total = count_result.scalar() or 0
    return {"words": result.scalars().all(), "total": total}


@router.post("/{word_id}/review")
async def review(word_id: int, body: ReviewIn, user: User = Depends(_get_user), session: AsyncSession = Depends(_get_session)):
    word = await session.get(Word, word_id)
    if not word or word.user_id != user.id:
        from fastapi import HTTPException, status
        raise HTTPException(status_code=404)
    sm2_update(word, body.knew)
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
