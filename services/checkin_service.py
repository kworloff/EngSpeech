import json
import re

from core.config import settings
from bot.texts.strings import LANG_FULL
from services.ai_service import _post_completion


async def generate_checkin_questions(topic: str, level: str) -> list[str]:
    """Generate 3 conversation questions tailored to user's topic and level."""
    prompt = f"""Generate exactly 3 engaging conversation questions in English for a language learner.

Level: {level}
Topic: {topic}

Rules:
- Questions should feel like natural small talk, not an exam
- Adapt complexity to level: {level} (A1=very simple, C2=complex)
- Make questions open-ended so the learner has to express opinions or describe experiences
- Each question should be different in style (e.g., one opinion, one experience, one hypothetical)
- Return ONLY a JSON array of 3 strings, no other text

Example output:
["What do you usually do on weekends?", "If you could live anywhere in the world, where would it be and why?", "What's your favourite thing about your job?"]"""

    raw = await _post_completion(
        [{"role": "user", "content": prompt}],
        model=settings.OPENROUTER_MODEL_FREE,
    )
    # Strip HTML that _fix_formatting may have added
    raw = re.sub(r"<[^>]+>", "", raw).strip()
    # Extract JSON array
    match = re.search(r"\[.*\]", raw, re.DOTALL)
    if match:
        return json.loads(match.group(0))
    # Fallback: split by newlines
    lines = [l.strip().strip('"').strip("'").strip("1234567890.)- ") for l in raw.splitlines() if l.strip()]
    return [l for l in lines if l][:3]


async def evaluate_checkin_answer(question: str, answer: str, level: str, native_lang: str = "ru") -> str:
    """Return brief feedback on a check-in answer (grammar, vocabulary, naturalness)."""
    lang_name = LANG_FULL.get(native_lang, "Russian")
    prompt = f"""You are an English tutor. Give brief, encouraging feedback on the student's answer.

Student level: {level}
Question: {question}
Student's answer: {answer}

Feedback format (Telegram HTML, 3–5 lines max):
1. One-line reaction to the content (show you read it — friendly)
2. Grammar: mention 1 correction if needed, or "✅ Grammar looks good!"
3. Vocabulary: suggest 1 better/more natural word/phrase if applicable
4. Naturalness: rate the overall flow (Natural / Almost natural / Could sound more natural)

End with a short encouraging note in {lang_name} (1 line): <i>...</i>

Use only <b>, <i> HTML tags. Keep it concise."""

    return await _post_completion(
        [{"role": "user", "content": prompt}],
        model=settings.OPENROUTER_MODEL_FREE,
    )
