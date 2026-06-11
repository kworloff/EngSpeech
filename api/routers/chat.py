import json
import re
import time
from typing import AsyncGenerator

import httpx
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from api.auth import get_tg_user
from core.config import settings
from db.models import SubscriptionPlan, User
from db.session import async_session_maker
from services.ai_service import (
    SCENARIOS,
    SYSTEM_PROMPT,
    SCENARIO_SYSTEM_PROMPT,
    CUSTOM_SCENARIO_SYSTEM_PROMPT,
    WEAK_SECTION,
    _memory_context,
    parse_chat_metrics,
)
from services.xp_service import award_xp

router = APIRouter(prefix="/chat", tags=["chat"])

_REDIS_CTX_TTL = 86_400  # 24 h
_MAX_CONTEXT = 20

_METRICS_RE = re.compile(r"\[\[METRICS:([^\]]+)\]\]\s*$", re.MULTILINE)


def _get_redis():
    from redis.asyncio import Redis
    from core.config import settings
    return Redis.from_url(settings.REDIS_URL, decode_responses=True)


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


# ── Redis helpers ──────────────────────────────────────────────────────────────

async def _get_context(uid: int) -> list[dict]:
    r = _get_redis()
    raw = await r.get(f"ma:ctx:{uid}")
    await r.aclose()
    return json.loads(raw) if raw else []


async def _set_context(uid: int, ctx: list[dict]) -> None:
    r = _get_redis()
    await r.setex(f"ma:ctx:{uid}", _REDIS_CTX_TTL, json.dumps(ctx))
    await r.aclose()


async def _get_scenario(uid: int) -> str | None:
    r = _get_redis()
    val = await r.get(f"ma:scenario:{uid}")
    await r.aclose()
    return val


async def _set_scenario(uid: int, scenario_id: str | None) -> None:
    r = _get_redis()
    if scenario_id:
        await r.setex(f"ma:scenario:{uid}", _REDIS_CTX_TTL, scenario_id)
    else:
        await r.delete(f"ma:scenario:{uid}")
    await r.aclose()


async def _reset(uid: int) -> None:
    r = _get_redis()
    await r.delete(f"ma:ctx:{uid}", f"ma:scenario:{uid}")
    await r.aclose()


# ── Build system prompt ────────────────────────────────────────────────────────

def _build_system(user: User, scenario_id: str | None) -> str:
    level = user.level or "B1"
    weak = user.weak_topics or []
    mem = user.memory or {}

    weak_section = WEAK_SECTION.format(topics=", ".join(weak)) if weak else ""

    if scenario_id and scenario_id in SCENARIOS:
        sc = SCENARIOS[scenario_id]
        return SCENARIO_SYSTEM_PROMPT.format(
            character=sc["character"],
            level=level,
            weak_section=weak_section,
            role_description=sc["role_description"],
            context=sc["context"],
        ) + _memory_context(mem)

    return SYSTEM_PROMPT.format(level=level, weak_section=weak_section) + _memory_context(mem)


# ── OpenRouter SSE stream helper ───────────────────────────────────────────────

async def _stream_openrouter(messages: list[dict], model: str) -> AsyncGenerator[str, None]:
    async with httpx.AsyncClient(base_url=settings.OPENROUTER_BASE_URL, timeout=60) as client:
        async with client.stream(
            "POST",
            "/chat/completions",
            headers={"Authorization": f"Bearer {settings.OPENROUTER_API_KEY}"},
            json={"model": model, "messages": messages, "stream": True},
        ) as resp:
            resp.raise_for_status()
            async for line in resp.aiter_lines():
                if not line.startswith("data: "):
                    continue
                data = line[6:]
                if data == "[DONE]":
                    return
                try:
                    chunk = json.loads(data)
                    delta = chunk["choices"][0]["delta"].get("content", "")
                    if delta:
                        yield delta
                except Exception:
                    continue


# ── SSE generator ──────────────────────────────────────────────────────────────

async def _sse_chat(user: User, text: str, scenario_id: str | None) -> AsyncGenerator[bytes, None]:
    use_pro = user.subscription in (SubscriptionPlan.PRO, SubscriptionPlan.PREMIUM)
    model = settings.OPENROUTER_MODEL_PRO if use_pro else settings.OPENROUTER_MODEL_FREE

    ctx = await _get_context(user.id)
    ctx.append({"role": "user", "content": text})
    if len(ctx) > _MAX_CONTEXT:
        ctx = ctx[-_MAX_CONTEXT:]

    system = _build_system(user, scenario_id)
    messages = [{"role": "system", "content": system}] + ctx

    full_text = ""
    try:
        async for chunk in _stream_openrouter(messages, model):
            full_text += chunk
            payload = json.dumps({"t": chunk}, ensure_ascii=False)
            yield f"data: {payload}\n\n".encode()
    except Exception as e:
        yield f"data: {json.dumps({'error': str(e)})}\n\n".encode()
        return

    # Strip METRICS, store context
    clean_text = _METRICS_RE.sub("", full_text).rstrip()
    ctx.append({"role": "assistant", "content": full_text})
    await _set_context(user.id, ctx)

    # XP
    xp_earned = 0
    try:
        m = _METRICS_RE.search(full_text)
        if m:
            metrics: dict = {}
            for part in m.group(1).split(";"):
                if "=" in part:
                    k, v = part.split("=", 1)
                    try:
                        metrics[k.strip()] = int(v.strip())
                    except ValueError:
                        pass
            score = metrics.get("score", 5)
            vocab = metrics.get("vocab", 0)
            xp_earned = max(5, min(30, score * 2 + vocab * 2))
    except Exception:
        xp_earned = 5

    # We can't easily open a new DB session here, so send XP value to client
    # and let client ignore it — XP will be awarded via a separate endpoint if needed
    # For now award via a quick background approach
    done_payload = json.dumps({"done": True, "xp": xp_earned})
    yield f"data: {done_payload}\n\n".encode()


# ── Routes ─────────────────────────────────────────────────────────────────────

@router.get("/scenarios")
async def list_scenarios():
    return [
        {
            "id": k,
            "emoji": v["emoji"],
            "name": v["name"],
            "desc": v["desc"],
        }
        for k, v in SCENARIOS.items()
    ]


class MessageRequest(BaseModel):
    text: str
    scenario_id: str | None = None


@router.post("/stream")
async def chat_stream(
    body: MessageRequest,
    tg: dict = Depends(get_tg_user),
    session: AsyncSession = Depends(_get_session),
):
    user = await session.get(User, tg["id"])
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    if body.scenario_id:
        await _set_scenario(user.id, body.scenario_id)
    else:
        # Keep existing scenario
        current = await _get_scenario(user.id)
        body.scenario_id = current

    return StreamingResponse(
        _sse_chat(user, body.text, body.scenario_id),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


class XpRequest(BaseModel):
    xp: int


@router.post("/xp")
async def award_chat_xp(
    body: XpRequest,
    tg: dict = Depends(get_tg_user),
    session: AsyncSession = Depends(_get_session),
):
    """Award XP after a chat message (called by client after stream completes)."""
    user = await session.get(User, tg["id"])
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    xp = max(0, min(30, body.xp))
    if xp > 0:
        await award_xp(user, xp, "chat_message", session)
        await session.commit()
    return {"ok": True, "xp": xp}


@router.get("/context")
async def get_context(user: User = Depends(_get_user)):
    ctx = await _get_context(user.id)
    scenario = await _get_scenario(user.id)
    # Strip METRICS from assistant messages for display
    clean = []
    for msg in ctx:
        text = _METRICS_RE.sub("", msg["content"]).rstrip() if msg["role"] == "assistant" else msg["content"]
        clean.append({"role": msg["role"], "text": text})
    return {"messages": clean, "scenario_id": scenario}


@router.delete("/context")
async def reset_context(user: User = Depends(_get_user)):
    await _reset(user.id)
    return {"ok": True}


@router.post("/scenario")
async def set_scenario_endpoint(
    body: dict,
    user: User = Depends(_get_user),
):
    sid = body.get("scenario_id")
    await _reset(user.id)  # reset context when switching scenario
    await _set_scenario(user.id, sid)
    return {"ok": True}
