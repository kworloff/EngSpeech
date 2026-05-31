from datetime import datetime, timedelta, timezone

from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from db.models import Promocode, PromocodeActivation, SubscriptionPlan, User


class PromoError(Exception):
    pass


async def create_promo(
    session: AsyncSession,
    code: str,
    plan: str,
    days: int,
    max_activations: int,
    valid_days: int,
    admin_id: int,
) -> Promocode:
    code = code.strip().upper()
    if not code or not code.replace("_", "").replace("-", "").isalnum():
        raise PromoError("Код должен содержать только буквы, цифры, _ и -")
    if len(code) < 3 or len(code) > 32:
        raise PromoError("Код должен быть от 3 до 32 символов")
    if plan not in (SubscriptionPlan.BASIC, SubscriptionPlan.PRO, SubscriptionPlan.PREMIUM):
        raise PromoError("Неверный план")
    if days <= 0 or max_activations <= 0 or valid_days <= 0:
        raise PromoError("Все числа должны быть положительными")

    existing = (await session.execute(
        select(Promocode).where(Promocode.code == code)
    )).scalar_one_or_none()
    if existing:
        raise PromoError(f"Промокод <code>{code}</code> уже существует")

    promo = Promocode(
        code=code,
        plan=plan,
        days=days,
        max_activations=max_activations,
        expires_at=datetime.now(timezone.utc) + timedelta(days=valid_days),
        created_by=admin_id,
    )
    session.add(promo)
    await session.commit()
    await session.refresh(promo)
    return promo


async def activate_promo(session: AsyncSession, user: User, code: str) -> tuple[Promocode, datetime]:
    code = code.strip().upper()
    promo = (await session.execute(
        select(Promocode).where(Promocode.code == code)
    )).scalar_one_or_none()

    if not promo or not promo.is_active:
        raise PromoError("Промокод не найден или отключён")

    now = datetime.now(timezone.utc)
    expires_at = promo.expires_at if promo.expires_at.tzinfo else promo.expires_at.replace(tzinfo=timezone.utc)
    if now > expires_at:
        raise PromoError("Срок действия промокода истёк")

    if promo.activations_count >= promo.max_activations:
        raise PromoError("Все активации этого промокода уже использованы")

    already = (await session.execute(
        select(PromocodeActivation).where(
            PromocodeActivation.promocode_id == promo.id,
            PromocodeActivation.user_id == user.id,
        )
    )).scalar_one_or_none()
    if already:
        raise PromoError("Ты уже активировал этот промокод")

    # Продлеваем подписку
    current = user.subscription_until
    if current and current.tzinfo is None:
        current = current.replace(tzinfo=timezone.utc)
    base = max(current, now) if current else now
    new_until = base + timedelta(days=promo.days)

    user.subscription = promo.plan
    user.subscription_until = new_until
    user.subscription_via_promo = True

    session.add(PromocodeActivation(promocode_id=promo.id, user_id=user.id))
    promo.activations_count += 1
    await session.commit()
    return promo, new_until


async def list_promos(session: AsyncSession, archive: bool = False) -> list[Promocode]:
    now = datetime.now(timezone.utc)
    query = select(Promocode).order_by(desc(Promocode.created_at))
    promos = list((await session.execute(query)).scalars().all())
    result = []
    for p in promos:
        expires_at = p.expires_at if p.expires_at.tzinfo else p.expires_at.replace(tzinfo=timezone.utc)
        is_expired = now > expires_at
        is_exhausted = p.activations_count >= p.max_activations
        in_archive = is_expired or is_exhausted or not p.is_active
        if archive == in_archive:
            result.append(p)
    return result


async def get_promo_by_code(session: AsyncSession, code: str) -> Promocode | None:
    return (await session.execute(
        select(Promocode).where(Promocode.code == code.strip().upper())
    )).scalar_one_or_none()


async def get_promo_activations(session: AsyncSession, promo_id: int) -> list[tuple[User, datetime]]:
    result = await session.execute(
        select(User, PromocodeActivation.activated_at)
        .join(PromocodeActivation, PromocodeActivation.user_id == User.id)
        .where(PromocodeActivation.promocode_id == promo_id)
        .order_by(desc(PromocodeActivation.activated_at))
    )
    return [(row[0], row[1]) for row in result.all()]


async def deactivate_promo(session: AsyncSession, promo_id: int) -> bool:
    promo = await session.get(Promocode, promo_id)
    if not promo:
        return False
    promo.is_active = False
    await session.commit()
    return True
