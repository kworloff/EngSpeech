import base64
import json
import os
import re
import subprocess
import tempfile
from typing import AsyncGenerator

import httpx
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from api.auth import get_tg_user
from bot.texts.strings import LANG_FULL, ai_lang_instruction
from core.config import settings
from db.models import SubscriptionPlan, User
from db.session import async_session_maker
from services.ai_service import (
    INTERVIEW_SYSTEM,
    INTERVIEW_TRACKS,
    SCENARIOS,
    SYSTEM_PROMPT,
    SCENARIO_SYSTEM_PROMPT,
    WEAK_SECTION,
    _memory_context,
    interview_final_report,
    interview_open,
)
from services.message_store import save_message
from services.xp_service import award_xp
from api.tracking import track

router = APIRouter(prefix="/chat", tags=["chat"])

_REDIS_CTX_TTL = 86_400
_MAX_CONTEXT = 20
_METRICS_RE = re.compile(r"\[\[METRICS:[^\]]*\]\]")
_INTERVIEW_RE = re.compile(r"\[\[INTERVIEW:([^\]]+)\]\]")
_INTERVIEW_DONE_RE = re.compile(r"\[\[INTERVIEW_DONE\]\]")


def _get_redis():
    from redis.asyncio import Redis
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


# ── Redis: chat context ────────────────────────────────────────────────────────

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


# ── Redis: interview state ─────────────────────────────────────────────────────

async def _get_iv(uid: int) -> dict:
    r = _get_redis()
    track = await r.get(f"ma:iv:track:{uid}")
    qnum_raw = await r.get(f"ma:iv:qnum:{uid}")
    scores_raw = await r.get(f"ma:iv:scores:{uid}")
    ctx_raw = await r.get(f"ma:iv:ctx:{uid}")
    await r.aclose()
    return {
        "track": track,
        "qnum": int(qnum_raw) if qnum_raw else 1,
        "scores": json.loads(scores_raw) if scores_raw else [],
        "ctx": json.loads(ctx_raw) if ctx_raw else [],
    }


async def _save_iv(uid: int, state: dict) -> None:
    r = _get_redis()
    pipe = r.pipeline()
    if state.get("track"):
        pipe.setex(f"ma:iv:track:{uid}", _REDIS_CTX_TTL, state["track"])
    pipe.setex(f"ma:iv:qnum:{uid}", _REDIS_CTX_TTL, str(state["qnum"]))
    pipe.setex(f"ma:iv:scores:{uid}", _REDIS_CTX_TTL, json.dumps(state["scores"]))
    pipe.setex(f"ma:iv:ctx:{uid}", _REDIS_CTX_TTL, json.dumps(state["ctx"]))
    await pipe.execute()
    await r.aclose()


async def _reset_iv(uid: int) -> None:
    r = _get_redis()
    await r.delete(
        f"ma:iv:track:{uid}", f"ma:iv:qnum:{uid}",
        f"ma:iv:scores:{uid}", f"ma:iv:ctx:{uid}",
    )
    await r.aclose()


def _parse_iv_scores(tag_content: str) -> dict:
    scores: dict = {}
    for part in tag_content.split(";"):
        if "=" in part:
            k, v = part.split("=", 1)
            try:
                scores[k.strip()] = int(v.strip())
            except ValueError:
                pass
    return scores


# ── Build system prompt ────────────────────────────────────────────────────────

def _build_system(user: User, scenario_id: str | None) -> str:
    level = user.level or "B1"
    weak = user.weak_topics or []
    mem = user.memory or {}
    weak_section = WEAK_SECTION.format(topics=", ".join(weak)) if weak else ""
    lang = user.native_lang or "ru"
    lang_name = LANG_FULL.get(lang, "Russian")
    lang_instruction = ai_lang_instruction(lang)

    if scenario_id == "ielts":
        from services.ai_service import IELTS_MINIAPP_SYSTEM
        return IELTS_MINIAPP_SYSTEM.format(
            level=level,
            lang_instruction=lang_instruction,
        )

    if scenario_id and scenario_id in SCENARIOS:
        sc = SCENARIOS[scenario_id]
        return SCENARIO_SYSTEM_PROMPT.format(
            character=sc["character"],
            level=level,
            weak_section=weak_section,
            role_description=sc["role_description"],
            context=sc["context"],
            native_lang_name=lang_name,
            native_lang_instruction=lang_instruction,
        ) + _memory_context(mem)

    return SYSTEM_PROMPT.format(
        level=level,
        weak_section=weak_section,
        native_lang_name=lang_name,
        native_lang_instruction=lang_instruction,
    ) + _memory_context(mem)


# ── OpenRouter SSE stream ──────────────────────────────────────────────────────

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
                    delta = json.loads(data)["choices"][0]["delta"].get("content", "")
                    if delta:
                        yield delta
                except Exception:
                    continue


# ── SSE: free chat ─────────────────────────────────────────────────────────────

async def _sse_chat(user: User, text: str, scenario_id: str | None) -> AsyncGenerator[bytes, None]:
    use_pro = user.subscription in (SubscriptionPlan.PRO, SubscriptionPlan.PREMIUM)
    model = settings.OPENROUTER_MODEL_PRO if use_pro else settings.OPENROUTER_MODEL_FREE

    import asyncio
    asyncio.create_task(save_message(user.id, "user", text))

    ctx = await _get_context(user.id)
    ctx.append({"role": "user", "content": text})
    if len(ctx) > _MAX_CONTEXT:
        ctx = ctx[-_MAX_CONTEXT:]

    messages = [{"role": "system", "content": _build_system(user, scenario_id)}] + ctx

    full_text = ""
    try:
        async for chunk in _stream_openrouter(messages, model):
            full_text += chunk
            yield f"data: {json.dumps({'t': chunk}, ensure_ascii=False)}\n\n".encode()
    except Exception as e:
        yield f"data: {json.dumps({'error': str(e)})}\n\n".encode()
        return

    ctx.append({"role": "assistant", "content": full_text})
    await _set_context(user.id, ctx)

    xp_earned = 5
    try:
        m = _METRICS_RE.search(full_text)
        if m:
            metrics: dict = {}
            for part in m.group(0)[2:-2].split(";")[1:]:  # skip "METRICS:" prefix via full parse
                pass
        # simpler parse
        raw = _METRICS_RE.findall(full_text)
        if raw:
            metrics = {}
            for part in raw[-1].replace("[[METRICS:", "").rstrip("]").split(";"):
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
        pass

    yield f"data: {json.dumps({'done': True, 'xp': xp_earned})}\n\n".encode()


# ── SSE: interview answer ──────────────────────────────────────────────────────

async def _sse_interview(user: User, answer: str) -> AsyncGenerator[bytes, None]:
    state = await _get_iv(user.id)
    track_id = state["track"]
    qnum = state["qnum"]
    total_q = 5

    if not track_id or track_id not in INTERVIEW_TRACKS:
        yield f"data: {json.dumps({'error': 'No active interview'})}\n\n".encode()
        return

    ctx = state["ctx"]
    ctx.append({"role": "user", "content": answer})

    track = INTERVIEW_TRACKS[track_id]
    system = INTERVIEW_SYSTEM.format(
        role=track["role"],
        level=user.level or "B1",
        track_name=track["name"],
        focus=track["focus"],
        q_num=qnum,
        total_q=total_q,
    )
    messages = [{"role": "system", "content": system}] + ctx

    full_text = ""
    try:
        async for chunk in _stream_openrouter(messages, settings.OPENROUTER_MODEL_PRO):
            full_text += chunk
            yield f"data: {json.dumps({'t': chunk}, ensure_ascii=False)}\n\n".encode()
    except Exception as e:
        yield f"data: {json.dumps({'error': str(e)})}\n\n".encode()
        return

    # Extract interview scores
    scores = list(state["scores"])
    score_match = _INTERVIEW_RE.search(full_text)
    if score_match:
        scores.append(_parse_iv_scores(score_match.group(1)))

    is_last = bool(_INTERVIEW_DONE_RE.search(full_text))
    clean = _INTERVIEW_RE.sub("", _INTERVIEW_DONE_RE.sub("", full_text)).rstrip()
    ctx.append({"role": "assistant", "content": clean})

    new_qnum = qnum + 1
    await _save_iv(user.id, {
        "track": track_id,
        "qnum": new_qnum,
        "scores": scores,
        "ctx": ctx,
    })

    if is_last:
        report = await interview_final_report(track_id, user.level or "B1", scores, qnum)
        yield f"data: {json.dumps({'done': True, 'is_last': True, 'report': report, 'qnum': qnum, 'total': total_q})}\n\n".encode()
    else:
        yield f"data: {json.dumps({'done': True, 'is_last': False, 'qnum': new_qnum, 'total': total_q})}\n\n".encode()


# ── Voice transcription ────────────────────────────────────────────────────────

def _audio_to_wav(data: bytes) -> bytes:
    """Convert any audio format to 16kHz mono WAV via ffmpeg (pipe, format-agnostic)."""
    proc = subprocess.run(
        [
            "ffmpeg", "-y",
            "-f", "lavfi", "-i", "anullsrc=r=16000:cl=mono",  # dummy source, will be overridden
            "-i", "pipe:0",
            "-map", "1:a",
            "-ar", "16000", "-ac", "1",
            "-f", "wav", "pipe:1",
        ],
        input=data,
        capture_output=True,
    )
    if proc.returncode == 0 and proc.stdout:
        return proc.stdout
    # Fallback: write to temp file (handles formats ffmpeg can't pipe)
    with tempfile.NamedTemporaryFile(suffix=".input", delete=False) as f:
        f.write(data)
        src = f.name
    dst = src + ".wav"
    try:
        subprocess.run(
            ["ffmpeg", "-y", "-i", src, "-ar", "16000", "-ac", "1", dst],
            check=True, capture_output=True,
        )
        with open(dst, "rb") as f:
            return f.read()
    finally:
        for p in (src, dst):
            if os.path.exists(p):
                os.unlink(p)


# ── Routes ─────────────────────────────────────────────────────────────────────

@router.get("/scenarios")
async def list_scenarios(tg: dict = Depends(get_tg_user), session: AsyncSession = Depends(_get_session)):
    user = await session.get(User, tg["id"])
    lang = (user.native_lang or "ru") if user else "ru"

    def _loc(field: dict | str) -> str:
        if isinstance(field, dict):
            return field.get(lang) or field.get("ru", "")
        return field

    return [
        {"id": k, "emoji": v["emoji"], "name": _loc(v["name"]), "desc": _loc(v["desc"])}
        for k, v in SCENARIOS.items()
    ]


@router.get("/interview/tracks")
async def list_interview_tracks():
    return [
        {"id": k, "emoji": v["emoji"], "name": v["name"], "desc": v["desc"]}
        for k, v in INTERVIEW_TRACKS.items()
    ]


@router.post("/ielts/start")
async def ielts_start_miniapp(
    tg: dict = Depends(get_tg_user),
    session: AsyncSession = Depends(_get_session),
):
    from services.ai_service import ielts_open
    user = await session.get(User, tg["id"])
    if not user:
        raise HTTPException(status_code=404)

    opening = await ielts_open(user.level or "B1")
    ctx = [{"role": "assistant", "content": opening}]
    await _set_context(user.id, ctx)
    await _set_scenario(user.id, "ielts")
    await track(user.id, "miniapp_ielts")
    return {"text": opening}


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

    scenario_id = body.scenario_id
    if scenario_id:
        await _set_scenario(user.id, scenario_id)
    else:
        scenario_id = await _get_scenario(user.id)

    await track(user.id, "miniapp_chat")
    return StreamingResponse(
        _sse_chat(user, body.text, scenario_id),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


class XpRequest(BaseModel):
    xp: int


@router.post("/xp")
async def award_chat_xp(
    body: XpRequest,
    tg: dict = Depends(get_tg_user),
    session: AsyncSession = Depends(_get_session),
):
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
    clean = []
    for msg in ctx:
        text = msg["content"]
        if msg["role"] == "assistant":
            text = _METRICS_RE.sub("", text).rstrip()
        clean.append({"role": msg["role"], "text": text})
    return {"messages": clean, "scenario_id": scenario}


@router.delete("/context")
async def reset_context(user: User = Depends(_get_user)):
    await _reset(user.id)
    return {"ok": True}


@router.post("/scenario")
async def set_scenario_endpoint(body: dict, user: User = Depends(_get_user)):
    sid = body.get("scenario_id")
    await _reset(user.id)
    await _set_scenario(user.id, sid)
    return {"ok": True}


# ── Interview routes ───────────────────────────────────────────────────────────

class InterviewStartRequest(BaseModel):
    track_id: str


@router.post("/interview/start")
async def interview_start(
    body: InterviewStartRequest,
    tg: dict = Depends(get_tg_user),
    session: AsyncSession = Depends(_get_session),
):
    if body.track_id not in INTERVIEW_TRACKS:
        raise HTTPException(status_code=400, detail="Invalid track")
    user = await session.get(User, tg["id"])
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    await _reset_iv(user.id)
    await track(user.id, "miniapp_interview")
    first_q = await interview_open(body.track_id, user.level or "B1")

    ctx = [{"role": "assistant", "content": first_q}]
    await _save_iv(user.id, {"track": body.track_id, "qnum": 1, "scores": [], "ctx": ctx})

    return {"question": first_q, "qnum": 1, "total": 5}


class InterviewAnswerRequest(BaseModel):
    answer: str


@router.post("/interview/stream")
async def interview_stream(
    body: InterviewAnswerRequest,
    tg: dict = Depends(get_tg_user),
    session: AsyncSession = Depends(_get_session),
):
    user = await session.get(User, tg["id"])
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    return StreamingResponse(
        _sse_interview(user, body.answer),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


# ── Voice transcription ────────────────────────────────────────────────────────

@router.post("/transcribe")
async def transcribe_voice(
    file: UploadFile = File(...),
    tg: dict = Depends(get_tg_user),
):
    data = await file.read()
    try:
        wav = _audio_to_wav(data)
    except Exception as e:
        raise HTTPException(status_code=422, detail=f"Audio conversion failed: {e}")

    audio_b64 = base64.b64encode(wav).decode()

    async with httpx.AsyncClient(base_url=settings.OPENROUTER_BASE_URL, timeout=30) as client:
        resp = await client.post(
            "/chat/completions",
            headers={"Authorization": f"Bearer {settings.OPENROUTER_API_KEY}"},
            json={
                "model": settings.OPENROUTER_MODEL_STT,
                "messages": [{
                    "role": "user",
                    "content": [
                        {
                            "type": "text",
                            "text": (
                                "Transcribe this English audio exactly. "
                                "If any word is unclear or possibly mispronounced, wrap it in [?word?]. "
                                "Return ONLY the transcription, no explanations."
                            ),
                        },
                        {"type": "input_audio", "input_audio": {"data": audio_b64, "format": "wav"}},
                    ],
                }],
            },
        )
        resp.raise_for_status()
        raw = resp.json()["choices"][0]["message"]["content"].strip()

    # Strip [?..?] markers (pronunciation hints)
    text = re.sub(r'\[\?(.+?)\?\]', r'\1', raw).strip()
    return {"text": text}


# ── Shadowing ──────────────────────────────────────────────────────────────────

@router.get("/shadow/phrase")
async def get_shadow_phrase(user: User = Depends(_get_user)):
    from services.shadowing_service import generate_shadow_phrase
    phrase = await generate_shadow_phrase(user.level or "B1")
    return {"phrase": phrase}


@router.post("/shadow/tts")
async def get_shadow_tts(body: dict, tg: dict = Depends(get_tg_user)):
    phrase = body.get("phrase", "").strip()
    if not phrase:
        raise HTTPException(status_code=400, detail="phrase required")
    try:
        import edge_tts
        communicate = edge_tts.Communicate(phrase, "en-US-GuyNeural")
        chunks: list[bytes] = []
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                chunks.append(chunk["data"])
        mp3 = b"".join(chunks)
        return {"audio": base64.b64encode(mp3).decode()}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/shadow/score")
async def score_shadow_attempt(
    phrase: str = Form(...),
    file: UploadFile = File(...),
    tg: dict = Depends(get_tg_user),
    session: AsyncSession = Depends(_get_session),
):
    user = await session.get(User, tg["id"])
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    data = await file.read()
    try:
        wav = _audio_to_wav(data)
    except Exception as e:
        raise HTTPException(status_code=422, detail=f"Audio conversion failed: {e}")

    audio_b64 = base64.b64encode(wav).decode()

    async with httpx.AsyncClient(base_url=settings.OPENROUTER_BASE_URL, timeout=30) as client:
        resp = await client.post(
            "/chat/completions",
            headers={"Authorization": f"Bearer {settings.OPENROUTER_API_KEY}"},
            json={
                "model": settings.OPENROUTER_MODEL_STT,
                "messages": [{
                    "role": "user",
                    "content": [
                        {"type": "text", "text": "Transcribe this English audio exactly. Return ONLY the transcription."},
                        {"type": "input_audio", "input_audio": {"data": audio_b64, "format": "wav"}},
                    ],
                }],
            },
        )
        resp.raise_for_status()
        attempt = resp.json()["choices"][0]["message"]["content"].strip()

    from services.shadowing_service import score_shadow
    result = score_shadow(phrase, attempt)
    await track(user.id, "miniapp_shadow")

    xp = 20 if result["score"] >= 70 else 10
    await award_xp(user, xp, "shadowing", session)
    await session.commit()

    return {**result, "xp": xp, "attempt": attempt}
