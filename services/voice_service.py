import base64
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


def _mp3_to_ogg(mp3_data: bytes) -> bytes:
    """Convert MP3 → OGG OPUS via ffmpeg pipe."""
    proc = subprocess.run(
        ["ffmpeg", "-y", "-i", "pipe:0", "-c:a", "libopus", "-b:a", "48k", "-f", "ogg", "pipe:1"],
        input=mp3_data,
        capture_output=True,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"ffmpeg mp3→ogg failed: {proc.stderr.decode()[:200]}")
    return proc.stdout


# OpenAI TTS voice per accent (human-sounding, falls back to edge-tts if no key)
OPENAI_TTS_VOICES = {
    "american": "onyx",    # clear, authoritative male
    "british":  "fable",   # British-accented
    "neutral":  "alloy",   # balanced neutral
}
_EDGE_TTS_VOICES = {
    "american": "en-US-GuyNeural",
    "british":  "en-GB-RyanNeural",
    "neutral":  "en-US-GuyNeural",
}


async def _tts_openai(text: str, voice: str) -> bytes:
    from openai import AsyncOpenAI
    client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
    response = await client.audio.speech.create(
        model="tts-1",
        voice=voice,
        input=text,
        response_format="opus",
    )
    ogg_bytes = b"".join([chunk async for chunk in response.aiter_bytes()])
    return ogg_bytes


async def _tts_edge(text: str, voice: str) -> bytes:
    import edge_tts
    communicate = edge_tts.Communicate(text, voice)
    mp3_chunks: list[bytes] = []
    async for chunk in communicate.stream():
        if chunk["type"] == "audio":
            mp3_chunks.append(chunk["data"])
    if not mp3_chunks:
        raise ValueError("edge-tts returned no audio")
    return _mp3_to_ogg(b"".join(mp3_chunks))


async def tts(text: str, voice: str = "alloy") -> bytes:
    """
    TTS: OpenAI tts-1 if API key available, otherwise edge-tts fallback.
    `voice` is an OpenAI voice name (alloy/onyx/fable/nova/echo/shimmer).
    """
    if settings.OPENAI_API_KEY:
        return await _tts_openai(text, voice)
    edge_voice = _EDGE_TTS_VOICES.get(voice, "en-US-GuyNeural")
    return await _tts_edge(text, edge_voice)


def english_only(text: str) -> str:
    """Extract English portion of AI reply (before 🇷🇺 spoiler and feedback block)."""
    idx = text.find("🇷🇺")
    return text[:idx].strip() if idx != -1 else text.strip()


_EMOJI_RE = re.compile(
    "["
    "\U0001F000-\U0001FAFF"  # broad emoji block
    "\U00002600-\U000027BF"  # misc symbols (☀ ⚡ ✅ etc.)
    "\U0000FE00-\U0000FE0F"  # variation selectors
    "\U0001F900-\U0001F9FF"  # supplemental symbols
    "‍"                  # zero-width joiner
    "]+",
    flags=re.UNICODE,
)


def tts_text(text: str) -> str:
    """Strip HTML tags and emoji from text for TTS."""
    clean = re.sub(r"<[^>]+>", "", text)
    clean = _EMOJI_RE.sub(" ", clean)
    return re.sub(r" {2,}", " ", clean).strip()
