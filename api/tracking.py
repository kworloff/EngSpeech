"""Lightweight feature tracking for Mini App API — mirrors bot/middlewares/user_middleware.py."""
from db.models import FeatureEvent
from db.session import async_session_maker


async def track(user_id: int, feature: str) -> None:
    try:
        async with async_session_maker() as session:
            session.add(FeatureEvent(user_id=user_id, feature=feature))
            await session.commit()
    except Exception:
        pass
