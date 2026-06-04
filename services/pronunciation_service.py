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
        try:
            duration = max(w.end for w in words if hasattr(w, "end"))
        except Exception:
            duration = len(words) / 2.5

    word_count = len(words)

    # Accuracy: mean word probability (Whisper confidence)
    probs = [
        float(w.probability)
        for w in words
        if hasattr(w, "probability") and w.probability is not None
    ]

    # Problem words: confidence < 0.65
    problem_words = [
        w.word.strip()
        for w in words
        if hasattr(w, "probability") and (w.probability or 1.0) < 0.65 and w.word.strip()
    ]

    if probs:
        accuracy = round(sum(probs) / len(probs) * 100)
    else:
        # Whisper didn't return probabilities — estimate from problem_words ratio
        problem_ratio = len(problem_words) / max(1, word_count)
        accuracy = max(0, round((1 - problem_ratio) * 100))

    # Fluency: WPM mapped to 0-100. Sweet spot 110-160 WPM = high score.
    wpm = word_count / duration * 60 if duration > 0 else 0
    if wpm < 60:
        fluency = round(wpm / 60 * 60)          # very slow: linear 0→60
    elif wpm <= 160:
        fluency = round(60 + (wpm - 60) / 100 * 40)  # 60→160 WPM maps to 60→100
    else:
        fluency = max(50, round(100 - (wpm - 160) / 10))  # penalty for too fast

    fluency = max(0, min(100, fluency))

    # Overall: accuracy weighted more
    overall = round(accuracy * 0.6 + fluency * 0.4)

    return {
        "accuracy": accuracy,
        "fluency": fluency,
        "overall": overall,
        "wpm": round(wpm),
        "word_count": word_count,
        "duration": round(duration, 1),
        "problem_words": problem_words[:5],
        "has_probs": bool(probs),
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
    ov = scores["overall"]

    acc_note = " <i>(оценка по контексту)</i>" if not scores.get("has_probs") else ""

    lines = [
        "🎤 <b>Оценка произношения</b>",
        "",
        f"Точность:  <b>{acc}/100</b>  {_bar(acc)}{acc_note}",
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
