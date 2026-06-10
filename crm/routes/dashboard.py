from collections import defaultdict
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Request
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from crm.templating import templates
from crm.deps import get_db, require_admin
from db.models import FeatureEvent, FunnelEvent, Payment, SubscriptionPlan, User

FEATURE_LABELS = {
    "chat": "💬 Чат (текст)",
    "voice": "🎤 Голосовые",
    "lessons": "🎯 Уроки",
    "courses": "📘 Курсы",
    "scenarios": "🎭 Сценарии",
    "vocab": "📚 Словарь",
    "daily": "📅 Задания",
    "checkin": "✅ Чек-ин",
    "shadowing": "🗣 Shadowing",
    "duel": "⚔️ Дуэли",
    "interview": "💼 Интервью",
    "analytics": "📊 Аналитика",
    "real_english": "🌍 Реальный English",
    "translate_reply": "↩️ Перевод пересланного",
    "level_test": "🧪 Тест уровня",
    "tools": "🛠 Инструменты (меню)",
    "tools_image": "📸 Перевод картинок",
    "tools_grammar": "✍️ Грамматика",
    "tools_rewrite": "🔄 Рерайтер",
    "tools_email": "📧 Email",
    "tools_level": "🔍 Анализ уровня",
}

LANG_TO_COUNTRY = {
    "ru": ("Россия", "🇷🇺"),
    "uk": ("Украина", "🇺🇦"),
    "be": ("Беларусь", "🇧🇾"),
    "kk": ("Казахстан", "🇰🇿"),
    "uz": ("Узбекистан", "🇺🇿"),
    "en": ("Англоязычные", "🇬🇧"),
    "de": ("Германия", "🇩🇪"),
    "fr": ("Франция", "🇫🇷"),
    "es": ("Испания", "🇪🇸"),
    "it": ("Италия", "🇮🇹"),
    "tr": ("Турция", "🇹🇷"),
    "az": ("Азербайджан", "🇦🇿"),
    "hy": ("Армения", "🇦🇲"),
    "ka": ("Грузия", "🇬🇪"),
    "pl": ("Польша", "🇵🇱"),
    "cs": ("Чехия", "🇨🇿"),
    "ro": ("Румыния", "🇷🇴"),
    "lt": ("Литва", "🇱🇹"),
    "lv": ("Латвия", "🇱🇻"),
    "et": ("Эстония", "🇪🇪"),
    "zh": ("Китай", "🇨🇳"),
    "ar": ("Арабский мир", "🇸🇦"),
    "pt": ("Португалия", "🇵🇹"),
    "nl": ("Нидерланды", "🇳🇱"),
    "sv": ("Швеция", "🇸🇪"),
    "fi": ("Финляндия", "🇫🇮"),
}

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

    # Feature usage: events + unique users, 7/30 days
    feature_usage = {}
    for period_key, since in (("7d", seven_days_ago), ("30d", thirty_days_ago)):
        rows = (await session.execute(
            select(
                FeatureEvent.feature,
                func.count(FeatureEvent.id).label("events"),
                func.count(func.distinct(FeatureEvent.user_id)).label("users"),
            )
            .where(FeatureEvent.created_at >= since)
            .group_by(FeatureEvent.feature)
        )).all()
        for row in rows:
            entry = feature_usage.setdefault(row.feature, {
                "label": FEATURE_LABELS.get(row.feature, row.feature),
                "events_7d": 0, "users_7d": 0, "events_30d": 0, "users_30d": 0,
            })
            entry[f"events_{period_key}"] = row.events
            entry[f"users_{period_key}"] = row.users
    feature_usage = sorted(feature_usage.values(), key=lambda x: x["users_30d"], reverse=True)

    # Retention: users who sent 2+ and 10+ messages total
    returned_users = (
        await session.execute(
            select(func.count(User.id)).where(User.total_messages >= 2)
        )
    ).scalar() or 0

    engaged_users = (
        await session.execute(
            select(func.count(User.id)).where(User.total_messages >= 10)
        )
    ).scalar() or 0

    first_chat_count = funnel.get("first_chat", 0)
    retention_rate = round(returned_users / first_chat_count * 100) if first_chat_count else 0

    # Country stats by language_code
    lang_rows = (await session.execute(
        select(User.language_code, func.count(User.id).label("cnt"))
        .group_by(User.language_code)
        .order_by(func.count(User.id).desc())
    )).all()

    country_stats = []
    unknown_count = 0
    for lang, cnt in lang_rows:
        if lang and lang in LANG_TO_COUNTRY:
            name, flag = LANG_TO_COUNTRY[lang]
            country_stats.append({"flag": flag, "name": name, "code": lang, "count": cnt})
        else:
            unknown_count += cnt
    if unknown_count:
        country_stats.append({"flag": "🌐", "name": "Другие / неизвестно", "code": "?", "count": unknown_count})

    # Revenue last 30 days
    revenue_rows = (await session.execute(
        select(
            func.date(Payment.created_at).label('day'),
            Payment.method,
            func.sum(Payment.amount).label('total'),
            func.count(Payment.id).label('cnt'),
        )
        .where(Payment.created_at >= thirty_days_ago)
        .group_by(func.date(Payment.created_at), Payment.method)
        .order_by(func.date(Payment.created_at))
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

    # Build 30-day date labels
    days_30 = [(today_midnight - timedelta(days=i)).date() for i in range(29, -1, -1)]
    day_labels = [d.strftime("%d.%m") for d in days_30]

    # New users per day (last 30 days)
    new_per_day_rows = (await session.execute(
        select(func.date(User.created_at).label("day"), func.count(User.id).label("cnt"))
        .where(User.created_at >= thirty_days_ago)
        .group_by(func.date(User.created_at))
    )).all()
    new_per_day = defaultdict(int, {str(r.day): r.cnt for r in new_per_day_rows})

    # DAU per day (last 30 days)
    dau_per_day_rows = (await session.execute(
        select(func.date(User.last_active).label("day"), func.count(User.id).label("cnt"))
        .where(User.last_active >= thirty_days_ago)
        .group_by(func.date(User.last_active))
    )).all()
    dau_per_day = defaultdict(int, {str(r.day): r.cnt for r in dau_per_day_rows})

    # Revenue per day RUB (last 30 days)
    rev_per_day = defaultdict(float)
    for row in revenue_rows:
        if row.method != "stars":
            rev_per_day[row.day.strftime("%Y-%m-%d")] += float(row.total or 0)

    chart_new_users = [new_per_day[str(d)] for d in days_30]
    chart_dau       = [dau_per_day[str(d)] for d in days_30]
    chart_revenue   = [round(rev_per_day[d.strftime("%Y-%m-%d")], 2) for d in days_30]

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
            "feature_usage": feature_usage,
            "returned_users": returned_users,
            "engaged_users": engaged_users,
            "retention_rate": retention_rate,
            "country_stats": country_stats,
            "revenue_rows": revenue_rows,
            "total_revenue_rub": total_revenue_rub,
            "method_breakdown": method_breakdown,
            "day_labels": day_labels,
            "chart_new_users": chart_new_users,
            "chart_dau": chart_dau,
            "chart_revenue": chart_revenue,
        },
    )
