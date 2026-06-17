"""Сохранение истории переписки пользователя (последние MAX_MESSAGES на юзера)."""
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from db.models import ChatMessage
from db.session import async_session_maker

MAX_MESSAGES = 100  # хранить на пользователя


async def save_message(user_id: int, role: str, text: str) -> None:
    """Сохраняет одно сообщение и обрезает историю до MAX_MESSAGES."""
    if not text or not text.strip():
        return
    async with async_session_maker() as session:
        session.add(ChatMessage(user_id=user_id, role=role, text=text[:4000]))
        await session.flush()

        # Удаляем всё что старше последних MAX_MESSAGES
        subq = (
            select(ChatMessage.id)
            .where(ChatMessage.user_id == user_id)
            .order_by(ChatMessage.created_at.desc())
            .offset(MAX_MESSAGES)
        )
        await session.execute(
            delete(ChatMessage).where(ChatMessage.id.in_(subq))
        )
        await session.commit()


async def get_messages(session: AsyncSession, user_id: int, limit: int = 100) -> list[ChatMessage]:
    result = await session.execute(
        select(ChatMessage)
        .where(ChatMessage.user_id == user_id)
        .order_by(ChatMessage.created_at.asc())
        .limit(limit)
    )
    return list(result.scalars().all())
