from loguru import logger

from core.config import settings


async def analyze_pronunciation(ogg_bytes: bytes) -> dict | None:
    """
    Scores pronunciation using Whisper verbose_json.
    Accuracy = segment avg_logprob (real Whisper confidence, not word probability).
    Fluency  = WPM with a natural-speech curve.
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
    segments = getattr(transcript, "segments", None) or []

    if not words and not segments:
        return None

    word_count = len(words)

    # Duration
    duration = float(getattr(transcript, "duration", 0) or 0)
    if duration <= 0 and words:
        try:
            duration = max(w.end for w in words if hasattr(w, "end"))
        except Exception:
            duration = word_count / 2.5

    # ── Accuracy via avg_logprob ──────────────────────────────────────────────
    # avg_logprob is a real confidence signal: 0.0 = perfect, -1.0+ = unclear.
    # Typical ranges: > -0.2 excellent, -0.2..-0.45 good, -0.45..-0.7 fair, < -0.7 poor.
    if segments:
        avg_logprob = sum(
            float(getattr(s, "avg_logprob", -0.5))
            for s in segments
        ) / len(segments)
        avg_no_speech = sum(
            float(getattr(s, "no_speech_prob", 0))
            for s in segments
        ) / len(segments)

        # Map logprob to 0-100: clamp range -0.8..0.0 → 0..100
        FLOOR = -0.8
        accuracy = max(0, min(100, round((avg_logprob - FLOOR) / (-FLOOR) * 100)))

        # Penalty for high no-speech probability (mumbling / silence)
        if avg_no_speech > 0.3:
            accuracy = round(accuracy * (1 - avg_no_speech * 0.5))
    else:
        # No segment data — neutral, mark as estimated
        accuracy = 50
        avg_logprob = None

    # ── Fluency via WPM ───────────────────────────────────────────────────────
    # Natural conversational English: 110-160 WPM = full score.
    # Too slow or too fast both reduce score.
    wpm = word_count / duration * 60 if duration > 0 else 0
    if wpm < 60:
        fluency = round(wpm / 60 * 55)
    elif wpm <= 160:
        fluency = round(55 + (wpm - 60) / 100 * 45)
    else:
        # Over 160 WPM — rushing, penalise
        fluency = max(40, round(100 - (wpm - 160) / 8))
    fluency = max(0, min(100, fluency))

    overall = round(accuracy * 0.6 + fluency * 0.4)

    # Problem words: only from word-level prob if available
    problem_words = [
        w.word.strip()
        for w in words
        if hasattr(w, "probability") and (w.probability or 1.0) < 0.65 and w.word.strip()
    ]

    lp_str = f"{avg_logprob:.3f}" if avg_logprob is not None else "n/a"
    logger.debug(f"[pronun] logprob={lp_str} acc={accuracy} wpm={round(wpm)} flu={fluency} overall={overall}")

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
    "american": "onyx",
    "british":  "fable",
    "neutral":  "alloy",
}


def tts_voice_for_accent(accent: str | None) -> str:
    return ACCENT_TTS_VOICES.get(accent or "american", "onyx")


def _bar(score: int) -> str:
    filled = round(score / 10)
    return "●" * filled + "○" * (10 - filled)


def format_pronunciation_result(scores: dict, target_accent: str | None = None) -> str:
    acc = scores["accuracy"]
    flu = scores["fluency"]
    ov  = scores["overall"]

    lines = [
        "🎤 <b>Оценка произношения</b>",
        "",
        f"Точность:  <b>{acc}/100</b>  {_bar(acc)}",
        f"Беглость: <b>{flu}/100</b>  {_bar(flu)}",
        f"Общий:    <b>{ov}/100</b>",
        "",
        f"Темп речи: <b>{scores['wpm']} слов/мин</b>",
    ]
    if scores.get("problem_words"):
        words_str = ", ".join(f"<i>{w}</i>" for w in scores["problem_words"])
        lines.append(f"Обратить внимание: {words_str}")
    if target_accent:
        label = ACCENT_LABELS.get(target_accent, target_accent)
        lines.append(f"Целевой акцент: <b>{label}</b>")
    if ov >= 85:
        lines.append("\n+15 XP — отличное произношение!")
    elif ov >= 70:
        lines.append("\n+5 XP — хорошее произношение!")

    return "\n".join(lines)
