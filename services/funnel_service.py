from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from db.models import FunnelEvent

# All tracked events
EVENTS = {
    "start",
    "onboarding_complete",
    "first_chat",
    "second_chat",
    "first_lesson",
    "paywall_seen",
    "subscription_bought",
    "tokens_bought",
}


async def log_event(session: AsyncSession, user_id: int, event: str) -> None:
    """Log a funnel event. Each event is logged at most once per user."""
    exists = (await session.execute(
        select(FunnelEvent.id)
        .where(FunnelEvent.user_id == user_id, FunnelEvent.event == event)
        .limit(1)
    )).scalar_one_or_none()
    if exists is None:
        session.add(FunnelEvent(user_id=user_id, event=event))
        await session.flush()
