"""
Redis-backed storage for per-user chat context.

Keys (all prefixed with "cs:"):
  cs:ctx:{uid}        — JSON list[dict]  (chat history)
  cs:activity:{uid}   — float timestamp  (last message time)
  cs:msg:{uid}        — str              (last user message, for clarify)
  cs:scenario:{uid}   — str              (active scenario_id)
  cs:topic:{uid}      — str              (custom scenario topic)

TTL: 24 hours — app logic resets earlier on session timeout or /newchat.
"""

import json
from typing import Any

from redis.asyncio import Redis

from core.config import settings

_redis: Redis | None = None
_TTL = 86_400  # 24 часа


def _r() -> Redis:
    global _redis
    if _redis is None:
        _redis = Redis.from_url(settings.REDIS_URL, decode_responses=True)
    return _redis


# ── Context (chat history) ─────────────────────────────────────────────────────

async def get_context(user_id: int) -> list[dict]:
    raw = await _r().get(f"cs:ctx:{user_id}")
    return json.loads(raw) if raw else []


async def set_context(user_id: int, context: list[dict]) -> None:
    await _r().setex(f"cs:ctx:{user_id}", _TTL, json.dumps(context))


# ── Activity timestamp ─────────────────────────────────────────────────────────

async def get_activity(user_id: int) -> float | None:
    raw = await _r().get(f"cs:activity:{user_id}")
    return float(raw) if raw else None


async def set_activity(user_id: int, ts: float) -> None:
    await _r().setex(f"cs:activity:{user_id}", _TTL, str(ts))


# ── Last user message (for clarify) ───────────────────────────────────────────

async def get_last_user_msg(user_id: int) -> str:
    return await _r().get(f"cs:msg:{user_id}") or ""


async def set_last_user_msg(user_id: int, text: str) -> None:
    await _r().setex(f"cs:msg:{user_id}", _TTL, text)


# ── Active scenario ────────────────────────────────────────────────────────────

async def get_scenario(user_id: int) -> str | None:
    return await _r().get(f"cs:scenario:{user_id}")


async def get_custom_topic(user_id: int) -> str | None:
    return await _r().get(f"cs:topic:{user_id}")


async def set_scenario(
    user_id: int,
    scenario_id: str,
    custom_topic: str | None = None,
) -> None:
    pipe = _r().pipeline()
    pipe.setex(f"cs:scenario:{user_id}", _TTL, scenario_id)
    if custom_topic is not None:
        pipe.setex(f"cs:topic:{user_id}", _TTL, custom_topic)
    else:
        pipe.delete(f"cs:topic:{user_id}")
    await pipe.execute()


# ── Full reset (newchat / session timeout) ─────────────────────────────────────

async def reset(user_id: int) -> None:
    await _r().delete(
        f"cs:ctx:{user_id}",
        f"cs:activity:{user_id}",
        f"cs:msg:{user_id}",
        f"cs:scenario:{user_id}",
        f"cs:topic:{user_id}",
    )
