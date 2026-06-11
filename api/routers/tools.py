import random

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from api.auth import get_tg_user
from api.tracking import track
from db.models import SubscriptionPlan, User
from db.session import async_session_maker
from services.ai_service import check_picture_description, grammar_check, improve_text
from services.xp_service import award_xp

router = APIRouter(prefix="/tools", tags=["tools"])

# Curated picsum seeds for interesting, describable scenes
_PICTURE_SEEDS = [
    10, 15, 20, 24, 25, 26, 29, 30, 37, 39,
    40, 42, 43, 45, 50, 57, 60, 65, 70, 74,
    80, 83, 90, 91, 92, 96, 100, 106, 110, 119,
    120, 126, 130, 133, 140, 142, 150, 160, 170, 180,
]


async def _get_session():
    async with async_session_maker() as s:
        yield s


async def _get_user(
    tg: dict = Depends(get_tg_user),
    session: AsyncSession = Depends(_get_session),
) -> User:
    user = await session.get(User, tg["id"])
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user


def _require_basic(user: User) -> bool:
    return user.subscription in (
        SubscriptionPlan.BASIC, SubscriptionPlan.PRO, SubscriptionPlan.PREMIUM
    )


# ── Grammar check ──────────────────────────────────────────────────────────────

class GrammarRequest(BaseModel):
    text: str


@router.post("/grammar")
async def tool_grammar(
    body: GrammarRequest,
    tg: dict = Depends(get_tg_user),
    session: AsyncSession = Depends(_get_session),
):
    user = await session.get(User, tg["id"])
    if not user:
        raise HTTPException(status_code=404)
    if not body.text.strip():
        raise HTTPException(status_code=400, detail="text required")

    result = await grammar_check(body.text.strip(), user.level or "B1")
    await track(user.id, "miniapp_grammar")
    await award_xp(user, 3, "tool_grammar", session)
    await session.commit()
    return result


# ── Improve text ───────────────────────────────────────────────────────────────

class ImproveRequest(BaseModel):
    text: str
    style: str = "native"


@router.post("/improve")
async def tool_improve(
    body: ImproveRequest,
    tg: dict = Depends(get_tg_user),
    session: AsyncSession = Depends(_get_session),
):
    user = await session.get(User, tg["id"])
    if not user:
        raise HTTPException(status_code=404)
    if not body.text.strip():
        raise HTTPException(status_code=400, detail="text required")
    if body.style not in ("formal", "native", "conversational", "simplified"):
        raise HTTPException(status_code=400, detail="invalid style")

    result = await improve_text(body.text.strip(), body.style, user.level or "B1")
    await track(user.id, "miniapp_improve")
    await award_xp(user, 3, "tool_improve", session)
    await session.commit()
    return result


# ── Picture description ────────────────────────────────────────────────────────

@router.get("/picture")
async def get_picture(tg: dict = Depends(get_tg_user)):
    seed = random.choice(_PICTURE_SEEDS)
    return {
        "image_url": f"https://picsum.photos/seed/{seed}/640/420",
        "seed": seed,
    }


class PictureCheckRequest(BaseModel):
    image_url: str
    description: str


@router.post("/picture/check")
async def check_picture(
    body: PictureCheckRequest,
    tg: dict = Depends(get_tg_user),
    session: AsyncSession = Depends(_get_session),
):
    user = await session.get(User, tg["id"])
    if not user:
        raise HTTPException(status_code=404)
    if not body.description.strip():
        raise HTTPException(status_code=400, detail="description required")

    result = await check_picture_description(body.image_url, body.description.strip(), user.level or "B1")
    await track(user.id, "miniapp_picture")
    xp = 10 if result.get("score", 0) >= 60 else 5
    await award_xp(user, xp, "tool_picture", session)
    await session.commit()
    return {**result, "xp": xp}
