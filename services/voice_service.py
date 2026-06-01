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


def _mp3_to_ogg(data: bytes) -> bytes:
    with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as f:
        f.write(data)
        src = f.name
    dst = src.replace(".mp3", ".ogg")
    try:
        subprocess.run(
            ["ffmpeg", "-y", "-i", src, "-c:a", "libopus", "-b:a", "48k", dst],
            check=True, capture_output=True,
        )
        with open(dst, "rb") as f:
            return f.read()
    finally:
        for p in (src, dst):
            if os.path.exists(p):
                os.unlink(p)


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


async def tts(text: str) -> bytes:
    """
    TTS via OpenRouter streaming audio output.
    Returns OGG OPUS bytes for Telegram send_voice.
    """
    audio_chunks: list[str] = []
    raw_lines: list[str] = []

    async with AsyncClient(base_url=settings.OPENROUTER_BASE_URL) as client:
        async with client.stream(
            "POST",
            "/chat/completions",
            headers={"Authorization": f"Bearer {settings.OPENROUTER_API_KEY}"},
            json={
                "model": settings.OPENROUTER_MODEL_TTS,
                "messages": [{"role": "user", "content": text[:4096]}],
                "modalities": ["text", "audio"],
                "audio": {"voice": "nova", "format": "mp3"},
                "stream": True,
            },
            timeout=60,
        ) as resp:
            async for line in resp.aiter_lines():
                raw_lines.append(line)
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
        raise ValueError(f"TTS: no audio data. Response lines: {raw_lines[:5]}")

    mp3_bytes = base64.b64decode("".join(audio_chunks))
    return _mp3_to_ogg(mp3_bytes) if mp3_bytes else b""


def english_only(text: str) -> str:
    """Extract English portion of AI reply (before 🇷🇺 spoiler and feedback block)."""
    idx = text.find("🇷🇺")
    return text[:idx].strip() if idx != -1 else text.strip()
