import csv
import io
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select, and_, or_
from sqlalchemy.ext.asyncio import AsyncSession

from crm.deps import get_db, require_admin
from db.models import FunnelEvent, Payment, SubscriptionPlan, TokenTransaction, User

router = APIRouter()


@router.get("/reports")
async def reports_page(
    request: Request,
    admin: dict = Depends(require_admin),
):
    from crm.templating import templates
    return templates.TemplateResponse("reports.html", {"request": request, "admin": admin})


def _csv_response(rows: list[list], headers: list[str], filename: str) -> StreamingResponse:
    buf = io.StringIO()
    writer = csv.writer(buf, dialect="excel")
    writer.writerow(headers)
    writer.writerows(rows)
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue().encode("utf-8-sig")]),   # utf-8-sig = BOM for Excel
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


# ── 1. Пользователи ───────────────────────────────────────────────────────────

@router.get("/reports/users.csv")
async def report_users(
    admin: dict = Depends(require_admin),
    session: AsyncSession = Depends(get_db),
):
    users = (await session.execute(
        select(User).order_by(User.created_at.desc())
    )).scalars().all()

    rows = []
    for u in users:
        rows.append([
            u.id,
            u.username or "",
            u.first_name,
            u.language_code or "",
            u.level,
            u.subscription,
            u.subscription_until.strftime("%Y-%m-%d") if u.subscription_until else "",
            u.xp,
            u.streak,
            u.tokens,
            u.total_messages,
            u.referred_by or "",
            "1" if u.is_banned else "0",
            u.created_at.strftime("%Y-%m-%d") if u.created_at else "",
            u.last_active.strftime("%Y-%m-%d %H:%M") if u.last_active else "",
        ])

    now = datetime.now(timezone.utc).strftime("%Y%m%d")
    return _csv_response(
        rows,
        headers=["id", "username", "first_name", "language", "level", "subscription",
                 "sub_until", "xp", "streak", "tokens", "total_messages",
                 "referred_by", "is_banned", "registered_at", "last_active"],
        filename=f"users_{now}.csv",
    )


# ── 2. Платежи ────────────────────────────────────────────────────────────────

@router.get("/reports/revenue.csv")
async def report_revenue(
    admin: dict = Depends(require_admin),
    session: AsyncSession = Depends(get_db),
):
    rows_raw = (await session.execute(
        select(Payment, User.username, User.first_name)
        .join(User, Payment.user_id == User.id)
        .order_by(Payment.created_at.desc())
    )).all()

    rows = []
    for p, username, first_name in rows_raw:
        rows.append([
            p.id,
            p.created_at.strftime("%Y-%m-%d %H:%M") if p.created_at else "",
            p.user_id,
            username or "",
            first_name,
            p.method,
            p.plan,
            p.amount,
            p.currency,
        ])

    now = datetime.now(timezone.utc).strftime("%Y%m%d")
    return _csv_response(
        rows,
        headers=["id", "date", "user_id", "username", "first_name",
                 "method", "plan", "amount", "currency"],
        filename=f"revenue_{now}.csv",
    )


# ── 3. Когортный анализ (недельные когорты, retention D7 / D30) ───────────────

@router.get("/reports/cohorts.csv")
async def report_cohorts(
    admin: dict = Depends(require_admin),
    session: AsyncSession = Depends(get_db),
):
    now = datetime.now(timezone.utc)
    # Берём когорты за последние 12 недель
    start = now - timedelta(weeks=12)

    all_users = (await session.execute(
        select(User.id, User.created_at, User.last_active, User.total_messages)
        .where(User.created_at >= start)
    )).all()

    # Группируем по неделе регистрации
    from collections import defaultdict
    cohorts: dict[str, list] = defaultdict(list)
    for uid, created_at, last_active, total_msgs in all_users:
        if not created_at:
            continue
        # ISO week: понедельник недели регистрации
        monday = (created_at - timedelta(days=created_at.weekday())).strftime("%Y-%m-%d")
        cohorts[monday].append({
            "created": created_at,
            "last_active": last_active,
            "total_messages": total_msgs or 0,
        })

    rows = []
    for week in sorted(cohorts.keys()):
        users = cohorts[week]
        total = len(users)
        week_dt = datetime.strptime(week, "%Y-%m-%d").replace(tzinfo=timezone.utc)

        d7_cutoff  = week_dt + timedelta(days=7)
        d30_cutoff = week_dt + timedelta(days=30)

        # Активен если последняя активность после порога (D7/D30 от даты регистрации когорты)
        def retained(u, cutoff):
            return bool(u["last_active"] and u["last_active"].replace(tzinfo=timezone.utc) >= cutoff)

        d7_ret  = sum(1 for u in users if retained(u, d7_cutoff))  if now >= d7_cutoff  else "-"
        d30_ret = sum(1 for u in users if retained(u, d30_cutoff)) if now >= d30_cutoff else "-"

        d7_pct  = f"{round(d7_ret  / total * 100)}%" if isinstance(d7_ret,  int) and total else "-"
        d30_pct = f"{round(d30_ret / total * 100)}%" if isinstance(d30_ret, int) and total else "-"

        engaged = sum(1 for u in users if u["total_messages"] >= 10)

        rows.append([week, total, d7_ret, d7_pct, d30_ret, d30_pct, engaged,
                     f"{round(engaged / total * 100)}%" if total else "0%"])

    now_str = now.strftime("%Y%m%d")
    return _csv_response(
        rows,
        headers=["cohort_week", "registered", "retained_d7", "d7_pct",
                 "retained_d30", "d30_pct", "engaged_10msg", "engagement_pct"],
        filename=f"cohorts_{now_str}.csv",
    )


# ── 5. Конверсия по каналам (acquisition_source) ───────────────────────────────

@router.get("/reports/channels.csv")
async def report_channels(
    admin: dict = Depends(require_admin),
    session: AsyncSession = Depends(get_db),
):
    from collections import defaultdict

    users = (await session.execute(
        select(User.id, User.acquisition_source)
    )).all()

    source_of: dict[int, str] = {
        uid: (src or "(без метки)") for uid, src in users
    }

    registered: dict[str, int] = defaultdict(int)
    for src in source_of.values():
        registered[src] += 1

    tracked_events = {"paywall_seen", "subscription_bought", "tokens_bought"}
    events = (await session.execute(
        select(FunnelEvent.user_id, FunnelEvent.event)
        .where(FunnelEvent.event.in_(tracked_events))
    )).all()

    counts: dict[str, dict[str, int]] = defaultdict(lambda: {"paywall_seen": 0, "subscription_bought": 0, "tokens_bought": 0})
    for user_id, event in events:
        src = source_of.get(user_id, "(без метки)")
        counts[src][event] += 1

    rows = []
    for src in sorted(registered.keys(), key=lambda s: -registered[s]):
        reg = registered[src]
        seen = counts[src]["paywall_seen"]
        subs = counts[src]["subscription_bought"]
        toks = counts[src]["tokens_bought"]
        conv_pct = f"{round(subs / reg * 100, 1)}%" if reg else "0%"
        rows.append([src, reg, seen, subs, toks, conv_pct])

    now_str = datetime.now(timezone.utc).strftime("%Y%m%d")
    return _csv_response(
        rows,
        headers=["source", "registered", "paywall_seen", "subscription_bought", "tokens_bought", "conversion_to_sub"],
        filename=f"channels_{now_str}.csv",
    )


# ── 4. Отток (churned paid users) ─────────────────────────────────────────────

@router.get("/reports/churn.csv")
async def report_churn(
    admin: dict = Depends(require_admin),
    session: AsyncSession = Depends(get_db),
):
    now = datetime.now(timezone.utc)

    # Платящие пользователи у которых подписка истекла (subscription=free, sub_until в прошлом)
    # Берём тех у кого было платёжное событие хоть раз
    churned_raw = (await session.execute(
        select(User, func.sum(Payment.amount).label("total_paid"), func.count(Payment.id).label("payments"))
        .join(Payment, Payment.user_id == User.id)
        .where(
            and_(
                User.subscription == SubscriptionPlan.FREE,
                or_(
                    User.subscription_until.is_(None),
                    User.subscription_until < now,
                )
            )
        )
        .group_by(User.id)
        .order_by(User.subscription_until.desc().nullslast())
    )).all()

    rows = []
    for u, total_paid, payments in churned_raw:
        churned_at = u.subscription_until
        days_since = (now - churned_at.replace(tzinfo=timezone.utc)).days if churned_at else ""
        rows.append([
            u.id,
            u.username or "",
            u.first_name,
            u.language_code or "",
            payments,
            round(total_paid or 0, 2),
            churned_at.strftime("%Y-%m-%d") if churned_at else "unknown",
            days_since,
            u.total_messages,
            u.xp,
            u.last_active.strftime("%Y-%m-%d") if u.last_active else "",
        ])

    now_str = now.strftime("%Y%m%d")
    return _csv_response(
        rows,
        headers=["user_id", "username", "first_name", "language",
                 "payments_count", "total_paid_rub", "churned_at", "days_since_churn",
                 "total_messages", "xp", "last_active"],
        filename=f"churn_{now_str}.csv",
    )
