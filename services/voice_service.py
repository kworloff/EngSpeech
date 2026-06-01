import base64
import json
import os
import re
import subprocess
import tempfile

from httpx import AsyncClient

from core.config import settings


def _ogg_to_wav(ogg_bytes: bytes) -> bytes:
    with tempfile.NamedTemporaryFile(suffix=".ogg", delete=False) as f:
        f.write(ogg_bytes)
        src = f.name
    dst = src.replace(".ogg", ".wav")
    try:
        subprocess.run(
            ["ffmpeg", "-y", "-i", src, dst],
            check=True, capture_output=True,
        )
        with open(dst, "rb") as f:
            return f.read()
    finally:
        for p in (src, dst):
            if os.path.exists(p):
                os.unlink(p)


def _pcm_to_ogg(pcm_data: bytes, sample_rate: int = 24000) -> bytes:
    """Convert raw PCM16 mono → OGG OPUS for Telegram voice."""
    with tempfile.NamedTemporaryFile(suffix=".ogg", delete=False) as f:
        dst = f.name
    try:
        proc = subprocess.run(
            [
                "ffmpeg", "-y",
                "-f", "s16le", "-ar", str(sample_rate), "-ac", "1",
                "-i", "pipe:0",
                "-c:a", "libopus", "-b:a", "48k",
                dst,
            ],
            input=pcm_data,
            check=True, capture_output=True,
        )
        with open(dst, "rb") as f:
            return f.read()
    finally:
        if os.path.exists(dst):
            os.unlink(dst)


async def transcribe(ogg_bytes: bytes) -> tuple[str, list[str]]:
    """
    STT via OpenRouter chat completions with input_audio.
    Returns (clean_text, unclear_words).
    """
    wav_bytes = _ogg_to_wav(ogg_bytes)
    audio_b64 = base64.b64encode(wav_bytes).decode()
    async with AsyncClient(base_url=settings.OPENROUTER_BASE_URL) as client:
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
                        {
                            "type": "input_audio",
                            "input_audio": {"data": audio_b64, "format": "wav"},
                        },
                    ],
                }],
            },
            timeout=30,
        )
        if not resp.is_success:
            raise ValueError(f"{resp.status_code}: {resp.text}")

    raw = resp.json()["choices"][0]["message"]["content"].strip()
    unclear = re.findall(r'\[\?(.+?)\?\]', raw)
    clean = re.sub(r'\[\?(.+?)\?\]', r'\1', raw).strip()
    return clean, unclear


async def _tts_local(text: str) -> bytes:
    """TTS via local Chatterbox server. Returns OGG bytes."""
    async with AsyncClient(base_url=settings.TTS_SERVER_URL) as client:
        resp = await client.post(
            "/api/tts",
            json={"text": text},
            timeout=120,
        )
        if not resp.is_success:
            raise ValueError(f"local TTS {resp.status_code}: {resp.text}")
        return resp.content


async def _tts_openrouter(text: str) -> bytes:
    """TTS via OpenRouter streaming audio. Returns OGG OPUS bytes."""
    audio_chunks: list[str] = []

    async with AsyncClient(base_url=settings.OPENROUTER_BASE_URL) as client:
        async with client.stream(
            "POST",
            "/chat/completions",
            headers={"Authorization": f"Bearer {settings.OPENROUTER_API_KEY}"},
            json={
                "model": settings.OPENROUTER_MODEL_TTS,
                "messages": [
                    {
                        "role": "system",
                        "content": "You are a text-to-speech system. Read the user's text aloud exactly as written, word for word. Do not add, remove, or change anything.",
                    },
                    {"role": "user", "content": text[:4096]},
                ],
                "modalities": ["text", "audio"],
                "audio": {"voice": "nova", "format": "pcm16"},
                "stream": True,
            },
            timeout=60,
        ) as resp:
            async for line in resp.aiter_lines():
                if not line.startswith("data: "):
                    continue
                payload = line[6:]
                if payload == "[DONE]":
                    break
                try:
                    chunk = json.loads(payload)
                    audio_data = (
                        chunk.get("choices", [{}])[0]
                        .get("delta", {})
                        .get("audio", {})
                        .get("data")
                    )
                    if audio_data:
                        audio_chunks.append(audio_data)
                except Exception:
                    continue

    if not audio_chunks:
        raise ValueError("TTS returned no audio data")

    pcm_bytes = base64.b64decode("".join(audio_chunks))
    return _pcm_to_ogg(pcm_bytes) if pcm_bytes else b""


async def tts(text: str) -> bytes:
    """
    TTS: tries local Chatterbox server first (if TTS_SERVER_URL set),
    falls back to OpenRouter.
    Returns OGG bytes for Telegram send_voice.
    """
    if settings.TTS_SERVER_URL:
        return await _tts_local(text)
    return await _tts_openrouter(text)


def english_only(text: str) -> str:
    """Extract English portion of AI reply (before 🇷🇺 spoiler and feedback block)."""
    idx = text.find("🇷🇺")
    return text[:idx].strip() if idx != -1 else text.strip()


def tts_text(text: str, max_chars: int = 300) -> str:
    """Return first ~2 sentences of text, stripped of HTML tags, max_chars limit."""
    import re
    clean = re.sub(r"<[^>]+>", "", text)
    # Split on sentence-ending punctuation followed by space/end
    sentences = re.split(r"(?<=[.!?])\s+", clean.strip())
    result = ""
    for s in sentences:
        if len(result) + len(s) > max_chars:
            break
        result = (result + " " + s).strip()
    return result or clean[:max_chars]
