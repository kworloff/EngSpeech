from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from db.models import SubscriptionPlan, User


async def get_or_create_user(
    session: AsyncSession,
    telegram_id: int,
    username: str | None,
    first_name: str,
    language_code: str | None = None,
) -> User:
    result = await session.execute(select(User).where(User.id == telegram_id))
    user = result.scalar_one_or_none()

    if user is None:
        user = User(
            id=telegram_id,
            username=username,
            first_name=first_name,
            language_code=language_code,
        )
        session.add(user)
        await session.commit()
        await session.refresh(user)
    else:
        # Обновляем изменившиеся данные
        changed = False
        if user.username != username:
            user.username = username
            changed = True
        if language_code and user.language_code != language_code:
            user.language_code = language_code
            changed = True
        if changed:
            await session.commit()

    return user


async def reset_daily_limits_if_needed(session: AsyncSession, user: User) -> None:
    now = datetime.now(timezone.utc)

    # Auto-downgrade expired subscriptions (only when subscription_until was explicitly set)
    if user.subscription != SubscriptionPlan.FREE and user.subscription_until is not None:
        until = user.subscription_until
        if until.tzinfo is None:
            until = until.replace(tzinfo=timezone.utc)
        if until < now:
            user.subscription = SubscriptionPlan.FREE

    reset_date = user.limits_reset_at.date() if user.limits_reset_at.tzinfo else user.limits_reset_at.replace(tzinfo=timezone.utc).date()

    if now.date() > reset_date:
        # Save yesterday's message count to activity log
        if user.messages_today > 0:
            yesterday = reset_date.isoformat()
            log = dict(user.activity_log or {})
            log[yesterday] = user.messages_today
            # Keep last 30 days only
            if len(log) > 30:
                for old_key in sorted(log.keys())[:-30]:
                    del log[old_key]
            user.activity_log = log
        user.messages_today = 0
        user.voices_today = 0
        user.limits_reset_at = now
        await session.commit()
