from loguru import logger

from core.config import settings


async def analyze_pronunciation(ogg_bytes: bytes) -> dict | None:
    """
    Sends audio to OpenAI Whisper verbose_json with word-level timestamps.
    Returns scores dict or None if API key not set or call fails.
    """
    if not settings.OPENAI_API_KEY:
        return None

    try:
        from openai import AsyncOpenAI
        client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)

        transcript = await client.audio.transcriptions.create(
            model="whisper-1",
            file=("audio.ogg", ogg_bytes, "audio/ogg"),
            response_format="verbose_json",
            timestamp_granularities=["word"],
        )
    except Exception as e:
        logger.warning(f"Whisper pronunciation call failed: {e}")
        return None

    words = getattr(transcript, "words", None) or []
    if not words:
        return None

    duration = float(getattr(transcript, "duration", 0) or 0)
    if duration <= 0:
        # Estimate from word timestamps as fallback
        try:
            duration = max(w.end for w in words if hasattr(w, "end"))
        except Exception:
            duration = len(words) / 2.5  # rough ~150 WPM fallback

    # Accuracy: mean word probability
    probs = [
        float(w.probability)
        for w in words
        if hasattr(w, "probability") and w.probability is not None
    ]
    accuracy = round(sum(probs) / len(probs) * 100) if probs else 0

    # Fluency: WPM vs 130 target (natural conversational pace)
    word_count = len(words)
    wpm = word_count / duration * 60 if duration > 0 else 0
    fluency = min(100, round(wpm / 130 * 100))

    # Overall: accuracy weighted more (pronunciation focus)
    overall = round(accuracy * 0.6 + fluency * 0.4)

    # Problem words: probability below threshold
    problem_words = [
        w.word.strip()
        for w in words
        if hasattr(w, "probability") and (w.probability or 1.0) < 0.65 and w.word.strip()
    ]

    return {
        "accuracy": accuracy,
        "fluency": fluency,
        "overall": overall,
        "wpm": round(wpm),
        "word_count": word_count,
        "duration": round(duration, 1),
        "problem_words": problem_words[:5],
    }


ACCENT_LABELS = {
    "american": "🇺🇸 American",
    "british":  "🇬🇧 British",
    "neutral":  "🌐 Neutral",
}

ACCENT_TTS_VOICES = {
    "american": "en-US-GuyNeural",
    "british":  "en-GB-RyanNeural",
    "neutral":  "en-US-GuyNeural",
}


def tts_voice_for_accent(accent: str | None) -> str:
    return ACCENT_TTS_VOICES.get(accent or "american", "en-US-GuyNeural")


def format_pronunciation_result(scores: dict, target_accent: str | None = None) -> str:
    def _bar(score: int) -> str:
        filled = score // 10
        return "█" * filled + "░" * (10 - filled)

    lines = [
        "🎤 <b>Оценка произношения</b>",
        "",
        f"📊 Точность:  <b>{scores['accuracy']}/100</b>  {_bar(scores['accuracy'])}",
        f"🌊 Беглость: <b>{scores['fluency']}/100</b>  {_bar(scores['fluency'])}",
        f"⭐ Общий:     <b>{scores['overall']}/100</b>",
        "",
        f"💬 Темп речи: {scores['wpm']} слов/мин",
    ]
    if scores.get("problem_words"):
        words_str = ", ".join(f"<i>{w}</i>" for w in scores["problem_words"])
        lines.append(f"⚠️ Обратить внимание: {words_str}")
    if target_accent:
        label = ACCENT_LABELS.get(target_accent, target_accent)
        lines.append(f"\n🎯 Целевой акцент: <b>{label}</b>")
    if scores["overall"] >= 85:
        lines.append("🌟 <b>+15 XP</b> — отличное произношение!")
    elif scores["overall"] >= 70:
        lines.append("✨ <b>+5 XP</b> — хорошее произношение!")

    return "\n".join(lines)
