from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Request
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from crm.templating import templates
from crm.deps import get_db, require_admin
from db.models import FunnelEvent, Payment, SubscriptionPlan, User

router = APIRouter()


@router.get("/")
async def dashboard(
    request: Request,
    admin: dict = Depends(require_admin),
    session: AsyncSession = Depends(get_db),
):
    now = datetime.now(timezone.utc)
    today_midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)
    seven_days_ago = now - timedelta(days=7)
    thirty_days_ago = now - timedelta(days=30)

    total_users = (await session.execute(select(func.count(User.id)))).scalar() or 0

    paid_users = (
        await session.execute(
            select(func.count(User.id)).where(User.subscription != SubscriptionPlan.FREE)
        )
    ).scalar() or 0

    plan_counts: dict[str, int] = {}
    for plan in SubscriptionPlan:
        count = (
            await session.execute(
                select(func.count(User.id)).where(User.subscription == plan)
            )
        ).scalar() or 0
        plan_counts[plan.value] = count

    new_today = (
        await session.execute(
            select(func.count(User.id)).where(User.created_at >= today_midnight)
        )
    ).scalar() or 0

    new_7d = (
        await session.execute(
            select(func.count(User.id)).where(User.created_at >= seven_days_ago)
        )
    ).scalar() or 0

    new_30d = (
        await session.execute(
            select(func.count(User.id)).where(User.created_at >= thirty_days_ago)
        )
    ).scalar() or 0

    dau = (
        await session.execute(
            select(func.count(User.id)).where(User.last_active >= today_midnight)
        )
    ).scalar() or 0

    wau = (
        await session.execute(
            select(func.count(User.id)).where(User.last_active >= seven_days_ago)
        )
    ).scalar() or 0

    total_messages = (
        await session.execute(select(func.sum(User.total_messages)))
    ).scalar() or 0

    top_xp_rows = (
        await session.execute(
            select(User).order_by(User.xp.desc()).limit(5)
        )
    ).scalars().all()

    top_streak_rows = (
        await session.execute(
            select(User).order_by(User.streak.desc()).limit(5)
        )
    ).scalars().all()

    funnel_rows = (
        await session.execute(
            select(FunnelEvent.event, func.count(FunnelEvent.id).label("cnt"))
            .group_by(FunnelEvent.event)
            .order_by(func.count(FunnelEvent.id).desc())
        )
    ).all()
    funnel = {row.event: row.cnt for row in funnel_rows}

    # Revenue last 30 days
    revenue_rows = (await session.execute(
        select(
            func.date_trunc('day', Payment.created_at).label('day'),
            Payment.method,
            func.sum(Payment.amount).label('total'),
            func.count(Payment.id).label('cnt'),
        )
        .where(Payment.created_at >= thirty_days_ago)
        .group_by(func.date_trunc('day', Payment.created_at), Payment.method)
        .order_by(func.date_trunc('day', Payment.created_at))
    )).all()

    # Total revenue RUB
    total_revenue_rub = (await session.execute(
        select(func.sum(Payment.amount)).where(Payment.currency == "RUB")
    )).scalar() or 0.0

    # Method breakdown (all time)
    method_breakdown = {}
    for row in (await session.execute(
        select(Payment.method, func.sum(Payment.amount).label('total'), func.count(Payment.id).label('cnt'))
        .group_by(Payment.method)
    )).all():
        method_breakdown[row.method] = {"total": float(row.total or 0), "cnt": row.cnt}

    return templates.TemplateResponse(
        "dashboard.html",
        {
            "request": request,
            "admin": admin,
            "total_users": total_users,
            "paid_users": paid_users,
            "plan_counts": plan_counts,
            "new_today": new_today,
            "new_7d": new_7d,
            "new_30d": new_30d,
            "dau": dau,
            "wau": wau,
            "total_messages": total_messages,
            "top_xp": top_xp_rows,
            "top_streak": top_streak_rows,
            "funnel": funnel,
            "revenue_rows": revenue_rows,
            "total_revenue_rub": total_revenue_rub,
            "method_breakdown": method_breakdown,
        },
    )
