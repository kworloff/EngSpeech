import re

from services.ai_service import _post_completion
from core.config import settings


_LEVEL_HINTS = {
    "A1": "very simple, 4-6 words, common everyday words only",
    "A2": "simple, 6-8 words, present/past tense",
    "B1": "intermediate, 8-12 words, varied vocabulary",
    "B2": "upper-intermediate, 10-14 words, natural idiomatic English",
    "C1": "advanced, 12-16 words, rich vocabulary and natural flow",
    "C2": "native-like, 12-18 words, natural complex sentence",
}


async def generate_shadow_phrase(level: str, topic: str | None = None) -> str:
    """Generate a natural English sentence for shadowing practice."""
    hint = _LEVEL_HINTS.get(level, _LEVEL_HINTS["B1"])
    topic_line = f" Topic: {topic}." if topic else ""
    prompt = (
        f"Generate ONE natural English sentence for pronunciation shadowing practice. "
        f"Level: {level} — {hint}.{topic_line} "
        f"Requirements: spoken English, no lists, no questions, no quotes. "
        f"Return ONLY the sentence, nothing else."
    )
    raw = await _post_completion(
        messages=[{"role": "user", "content": prompt}],
        model=settings.OPENROUTER_MODEL_FREE,
        max_tokens=80,
    )
    return raw.strip().strip('"').strip("'")


def _normalize(text: str) -> list[str]:
    text = text.lower()
    text = re.sub(r"[^\w\s']", "", text)
    return [w for w in text.split() if w]


def score_shadow(target: str, attempt: str) -> dict:
    """
    Word-level comparison of target phrase vs user's transcribed attempt.
    Returns score (0-100), wrong_words list (target→attempt pairs).
    """
    t_words = _normalize(target)
    a_words = _normalize(attempt)

    if not t_words:
        return {"score": 0, "wrong_words": [], "correct": 0, "total": 0}

    # Simple greedy word matching
    matched = set()
    a_remaining = list(a_words)
    correct = 0
    wrong = []

    for tw in t_words:
        if tw in a_remaining:
            a_remaining.remove(tw)
            correct += 1
        else:
            # Find closest word in attempt (character overlap)
            best = None
            best_score = 0
            for aw in a_remaining:
                sim = _similarity(tw, aw)
                if sim > best_score:
                    best_score = sim
                    best = aw
            if best and best_score >= 0.5:
                a_remaining.remove(best)
                wrong.append(f"{tw} → {best}")
                correct += 0.5  # partial credit
            else:
                wrong.append(tw)  # missed entirely

    score = round(correct / len(t_words) * 100)
    return {
        "score": min(100, score),
        "wrong_words": wrong[:6],
        "correct": int(correct),
        "total": len(t_words),
    }


def _similarity(a: str, b: str) -> float:
    """Simple character overlap ratio."""
    if not a or not b:
        return 0.0
    longer = max(len(a), len(b))
    matches = sum(ca == cb for ca, cb in zip(a, b))
    return matches / longer


def format_shadow_result(target: str, result: dict) -> str:
    score = result["score"]
    correct = result["correct"]
    total = result["total"]
    wrong = result["wrong_words"]

    if score >= 90:
        grade = "🏆 Отлично!"
        xp_note = "+20 XP"
    elif score >= 70:
        grade = "✅ Хорошо"
        xp_note = "+20 XP"
    elif score >= 50:
        grade = "📈 Неплохо, продолжай"
        xp_note = "+10 XP"
    else:
        grade = "🔄 Попробуй ещё раз"
        xp_note = "+10 XP"

    lines = [
        f"🎙 <b>Результат</b>  {grade}",
        "",
        f"Счёт: <b>{score}/100</b>  ({correct}/{total} слов)",
    ]

    if wrong:
        lines.append("")
        lines.append("Ошибки / пропуски:")
        for w in wrong:
            if "→" in w:
                t, a = w.split("→")
                lines.append(f"  • <i>{t.strip()}</i> → <code>{a.strip()}</code>")
            else:
                lines.append(f"  • <i>{w}</i> — пропущено")

    lines += ["", f"Фраза: <i>{target}</i>", f"{xp_note}"]
    return "\n".join(lines)
