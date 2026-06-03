from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.ext.asyncio import AsyncSession

from crm.templating import templates
from crm.auth import ADMIN_IDS
from crm.deps import get_db, require_admin
from db.models import Promocode, SubscriptionPlan
from services.promo_service import PromoError, create_promo, get_promo_activations, list_promos

router = APIRouter()

PAID_PLANS = [p.value for p in SubscriptionPlan if p != SubscriptionPlan.FREE]


@router.get("/promos")
async def promos_page(
    request: Request,
    admin: dict = Depends(require_admin),
    session: AsyncSession = Depends(get_db),
    error: str = "",
):
    active_promos = await list_promos(session, archive=False)
    archived_promos = await list_promos(session, archive=True)

    return templates.TemplateResponse(
        "promos.html",
        {
            "request": request,
            "admin": admin,
            "active_promos": active_promos,
            "archived_promos": archived_promos,
            "plans": PAID_PLANS,
            "error": error,
        },
    )


@router.get("/promos/{promo_id}")
async def promo_activations(
    promo_id: int,
    request: Request,
    admin: dict = Depends(require_admin),
    session: AsyncSession = Depends(get_db),
):
    promo = await session.get(Promocode, promo_id)
    if not promo:
        return RedirectResponse("/crm/promos")
    activations = await get_promo_activations(session, promo_id)
    return templates.TemplateResponse("promo_activations.html", {
        "request": request, "admin": admin, "promo": promo, "activations": activations
    })


@router.post("/promos/create")
async def create_promo_route(
    request: Request,
    code: str = Form(...),
    plan: str = Form(...),
    days: int = Form(...),
    max_activations: int = Form(...),
    valid_days: int = Form(...),
    admin: dict = Depends(require_admin),
    session: AsyncSession = Depends(get_db),
):
    admin_id = int(admin["sub"])
    try:
        await create_promo(
            session=session,
            code=code,
            plan=plan,
            days=days,
            max_activations=max_activations,
            valid_days=valid_days,
            admin_id=admin_id,
        )
    except PromoError as e:
        return RedirectResponse(f"/crm/promos?error={str(e)}", status_code=303)
    return RedirectResponse("/crm/promos", status_code=303)


@router.post("/promos/{promo_id}/disable")
async def disable_promo(
    request: Request,
    promo_id: int,
    admin: dict = Depends(require_admin),
    session: AsyncSession = Depends(get_db),
):
    from services.promo_service import deactivate_promo
    await deactivate_promo(session, promo_id)
    return RedirectResponse("/crm/promos", status_code=303)
