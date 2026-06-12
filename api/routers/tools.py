import base64
import io

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from PIL import Image
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from api.auth import get_tg_user
from api.tracking import track
from db.models import SubscriptionPlan, User
from db.session import async_session_maker
from services.ai_service import analyze_image, grammar_check, improve_text
from services.xp_service import award_xp

router = APIRouter(prefix="/tools", tags=["tools"])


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

    result = await grammar_check(body.text.strip(), user.level or "B1", user.native_lang or "ru")
    await track(user.id, "miniapp_grammar")
    await award_xp(session, user, "tool_grammar")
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

    result = await improve_text(body.text.strip(), body.style, user.level or "B1", user.native_lang or "ru")
    await track(user.id, "miniapp_improve")
    await award_xp(session, user, "tool_improve")
    await session.commit()
    return result


# ── Photo translation ──────────────────────────────────────────────────────────

@router.post("/translate-image")
async def translate_image(
    file: UploadFile = File(...),
    tg: dict = Depends(get_tg_user),
    session: AsyncSession = Depends(_get_session),
):
    user = await session.get(User, tg["id"])
    if not user:
        raise HTTPException(status_code=404)

    data = await file.read()

    # Convert any format (HEIC, PNG, WEBP…) to JPEG and cap at 1600px long edge
    try:
        img = Image.open(io.BytesIO(data)).convert("RGB")
        max_side = 1600
        if max(img.size) > max_side:
            img.thumbnail((max_side, max_side), Image.LANCZOS)
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=85)
        data = buf.getvalue()
    except Exception:
        pass  # keep original bytes if Pillow can't open it

    mime = "image/jpeg"
    image_b64 = base64.b64encode(data).decode()

    result = await analyze_image(image_b64, mime, user.level or "B1", user.native_lang or "ru")
    if not result.get("error"):
        await track(user.id, "miniapp_image")
        await award_xp(session, user, "tool_image")
        await session.commit()
    return result
