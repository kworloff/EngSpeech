import base64
import json

from httpx import AsyncClient

from core.config import settings


async def transcribe(ogg_bytes: bytes) -> tuple[str, list[str]]:
    """
    STT via OpenRouter /audio/transcriptions (Whisper-compatible endpoint).
    Returns (clean_text, unclear_words).
    """
    async with AsyncClient(base_url=settings.OPENROUTER_BASE_URL) as client:
        resp = await client.post(
            "/audio/transcriptions",
            headers={"Authorization": f"Bearer {settings.OPENROUTER_API_KEY}"},
            files={"file": ("audio.ogg", ogg_bytes, "audio/ogg")},
            data={"model": settings.OPENROUTER_MODEL_STT},
            timeout=30,
        )
        if not resp.is_success:
            raise ValueError(f"{resp.status_code}: {resp.text}")

    raw = resp.json().get("text", "").strip()
    return raw, []


async def tts(text: str) -> bytes:
    """
    TTS via OpenRouter streaming audio output.
    Returns OGG OPUS bytes for Telegram send_voice.
    """
    audio_chunks: list[str] = []

    async with AsyncClient(base_url=settings.OPENROUTER_BASE_URL) as client:
        async with client.stream(
            "POST",
            "/chat/completions",
            headers={"Authorization": f"Bearer {settings.OPENROUTER_API_KEY}"},
            json={
                "model": settings.OPENROUTER_MODEL_TTS,
                "messages": [{"role": "user", "content": text[:4096]}],
                "modalities": ["audio"],
                "audio": {"voice": "nova", "format": "opus"},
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

    return base64.b64decode("".join(audio_chunks))


def english_only(text: str) -> str:
    """Extract English portion of AI reply (before 🇷🇺 spoiler and feedback block)."""
    idx = text.find("🇷🇺")
    return text[:idx].strip() if idx != -1 else text.strip()
