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
    )
    return raw.strip().strip('"').strip("'")


def _normalize(text: str) -> list[str]:
    text = text.lower()
    text = re.sub(r"[^\w\s']", "", text)
    return [w for w in text.split() if w]


def _edit_distance(a: str, b: str) -> int:
    """Levenshtein distance between two strings."""
    m, n = len(a), len(b)
    dp = list(range(n + 1))
    for i in range(1, m + 1):
        prev, dp[0] = dp[0], i
        for j in range(1, n + 1):
            temp = dp[j]
            dp[j] = prev if a[i-1] == b[j-1] else 1 + min(prev, dp[j], dp[j-1])
            prev = temp
    return dp[n]


def _word_similarity(a: str, b: str) -> float:
    """Normalised similarity 0..1 based on edit distance."""
    if a == b:
        return 1.0
    longer = max(len(a), len(b))
    if longer == 0:
        return 1.0
    return 1 - _edit_distance(a, b) / longer


def score_shadow(target: str, attempt: str) -> dict:
    """
    Sequence-aware word comparison using difflib SequenceMatcher
    + fuzzy fallback for near-miss words.
    """
    import difflib

    t_words = _normalize(target)
    a_words = _normalize(attempt)

    if not t_words:
        return {"score": 0, "wrong_words": [], "correct": 0, "total": 0}

    # Sequence alignment — respects word order
    matcher = difflib.SequenceMatcher(None, t_words, a_words, autojunk=False)
    opcodes = matcher.get_opcodes()

    correct = 0.0
    wrong = []

    for tag, i1, i2, j1, j2 in opcodes:
        if tag == "equal":
            correct += i2 - i1
        elif tag == "replace":
            t_chunk = t_words[i1:i2]
            a_chunk = a_words[j1:j2]
            # Pair up words and give partial credit for near-matches
            for k in range(max(len(t_chunk), len(a_chunk))):
                tw = t_chunk[k] if k < len(t_chunk) else None
                aw = a_chunk[k] if k < len(a_chunk) else None
                if tw and aw:
                    sim = _word_similarity(tw, aw)
                    if sim >= 0.75:
                        correct += sim
                    else:
                        wrong.append(f"{tw} → {aw}")
                elif tw:
                    wrong.append(tw)   # missed
        elif tag == "delete":
            for tw in t_words[i1:i2]:
                wrong.append(tw)   # missed

    score = round(correct / len(t_words) * 100)
    return {
        "score": min(100, score),
        "wrong_words": wrong[:6],
        "correct": round(correct, 1),
        "total": len(t_words),
    }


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
