import base64
import json
import re

from httpx import AsyncClient

from core.config import settings


async def transcribe(ogg_bytes: bytes) -> tuple[str, list[str]]:
    """
    STT via OpenRouter multimodal model (input_audio).
    Returns (clean_text, unclear_words).
    Unclear words are flagged by the model as [?word?] — possible pronunciation issues.
    """
    audio_b64 = base64.b64encode(ogg_bytes).decode()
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
                            "type": "input_file",
                            "filename": "audio.ogg",
                            "file_data": f"data:audio/ogg;base64,{audio_b64}",
                        },
                        {
                            "type": "input_text",
                            "text": (
                                "Transcribe this English audio exactly. "
                                "If any word is unclear or possibly mispronounced, wrap it in [?word?]. "
                                "Return ONLY the transcription, no explanations."
                            ),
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
