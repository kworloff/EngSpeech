from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import desc, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from crm.templating import templates
from crm.deps import get_db, require_admin
from db.models import ChatMessage, SubscriptionPlan, TokenTransaction, User
from crm.routes.dashboard import LANG_TO_COUNTRY

router = APIRouter()

LIMIT = 50


@router.get("/users")
async def users_list(
    request: Request,
    admin: dict = Depends(require_admin),
    session: AsyncSession = Depends(get_db),
    search: str = "",
    plan: str = "",
    page: int = 1,
):
    query = select(User)

    if search:
        search_stripped = search.strip()
        if search_stripped.lstrip("-").isdigit():
            query = query.where(User.id == int(search_stripped))
        else:
            like = f"%{search_stripped}%"
            query = query.where(
                or_(
                    User.first_name.ilike(like),
                    User.username.ilike(like),
                )
            )

    if plan and plan in [p.value for p in SubscriptionPlan]:
        query = query.where(User.subscription == plan)

    count_query = select(User)
    if search:
        search_stripped = search.strip()
        if search_stripped.lstrip("-").isdigit():
            count_query = count_query.where(User.id == int(search_stripped))
        else:
            like = f"%{search_stripped}%"
            count_query = count_query.where(
                or_(
                    User.first_name.ilike(like),
                    User.username.ilike(like),
                )
            )
    if plan and plan in [p.value for p in SubscriptionPlan]:
        count_query = count_query.where(User.subscription == plan)

    from sqlalchemy import func
    total_count = (await session.execute(select(func.count()).select_from(count_query.subquery()))).scalar() or 0

    offset = (page - 1) * LIMIT
    query = query.order_by(desc(User.created_at)).offset(offset).limit(LIMIT)
    users = (await session.execute(query)).scalars().all()

    total_pages = max(1, (total_count + LIMIT - 1) // LIMIT)

    return templates.TemplateResponse(
        "users.html",
        {
            "request": request,
            "admin": admin,
            "users": users,
            "search": search,
            "plan": plan,
            "page": page,
            "total_pages": total_pages,
            "total_count": total_count,
            "plans": [p.value for p in SubscriptionPlan],
            "lang_map": LANG_TO_COUNTRY,
        },
    )


@router.get("/users/{user_id}")
async def user_detail(
    request: Request,
    user_id: int,
    admin: dict = Depends(require_admin),
    session: AsyncSession = Depends(get_db),
):
    user = await session.get(User, user_id)
    if not user:
        return RedirectResponse("/crm/users")

    transactions = (
        await session.execute(
            select(TokenTransaction)
            .where(TokenTransaction.user_id == user_id)
            .order_by(desc(TokenTransaction.created_at))
            .limit(10)
        )
    ).scalars().all()

    messages = (
        await session.execute(
            select(ChatMessage)
            .where(ChatMessage.user_id == user_id)
            .order_by(desc(ChatMessage.created_at))
            .limit(100)
        )
    ).scalars().all()

    lang = user.language_code
    country_flag, country_name = LANG_TO_COUNTRY.get(lang, ("🌐", lang or "—")) if lang else ("🌐", "—")

    return templates.TemplateResponse(
        "user_detail.html",
        {
            "request": request,
            "admin": admin,
            "user": user,
            "transactions": transactions,
            "messages": messages,
            "plans": [p.value for p in SubscriptionPlan],
            "country_flag": country_flag,
            "country_name": country_name,
            "lang_map": LANG_TO_COUNTRY,
        },
    )


@router.post("/users/{user_id}/subscription")
async def update_subscription(
    request: Request,
    user_id: int,
    plan: str = Form(...),
    days: int = Form(...),
    admin: dict = Depends(require_admin),
    session: AsyncSession = Depends(get_db),
):
    user = await session.get(User, user_id)
    if not user:
        return RedirectResponse(f"/crm/users/{user_id}", status_code=303)

    now = datetime.now(timezone.utc)
    if days > 0:
        current = user.subscription_until
        if current and current.tzinfo is None:
            current = current.replace(tzinfo=timezone.utc)
        base = max(current, now) if current else now
        user.subscription_until = base + timedelta(days=days)
    elif days < 0:
        user.subscription_until = None

    user.subscription = plan
    await session.commit()
    return RedirectResponse(f"/crm/users/{user_id}", status_code=303)


@router.post("/users/{user_id}/ban")
async def ban_user(
    user_id: int,
    admin: dict = Depends(require_admin),
    session: AsyncSession = Depends(get_db),
):
    user = await session.get(User, user_id)
    if user:
        user.is_banned = True
        await session.commit()
    return RedirectResponse(f"/crm/users/{user_id}", status_code=303)


@router.post("/users/{user_id}/unban")
async def unban_user(
    user_id: int,
    admin: dict = Depends(require_admin),
    session: AsyncSession = Depends(get_db),
):
    user = await session.get(User, user_id)
    if user:
        user.is_banned = False
        await session.commit()
    return RedirectResponse(f"/crm/users/{user_id}", status_code=303)


@router.post("/users/{user_id}/tokens")
async def adjust_tokens(
    request: Request,
    user_id: int,
    amount: int = Form(...),
    reason: str = Form(...),
    admin: dict = Depends(require_admin),
    session: AsyncSession = Depends(get_db),
):
    user = await session.get(User, user_id)
    if not user:
        return RedirectResponse(f"/crm/users/{user_id}", status_code=303)

    user.tokens = max(0, user.tokens + amount)
    tx = TokenTransaction(
        user_id=user_id,
        amount=amount,
        description=f"[CRM Admin] {reason}",
    )
    session.add(tx)
    await session.commit()
    return RedirectResponse(f"/crm/users/{user_id}", status_code=303)
