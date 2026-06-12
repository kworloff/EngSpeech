import json
import re

from httpx import AsyncClient

from core.config import settings


async def _call_ai(prompt: str) -> str:
    async with AsyncClient() as client:
        resp = await client.post(
            f"{settings.OPENROUTER_BASE_URL}/chat/completions",
            headers={"Authorization": f"Bearer {settings.OPENROUTER_API_KEY}"},
            json={
                "model": settings.OPENROUTER_MODEL_FREE,
                "messages": [{"role": "user", "content": prompt}],
            },
            timeout=30,
        )
        return resp.json()["choices"][0]["message"]["content"]


_CJK_RE = re.compile(r'[一-鿿㐀-䶿＀-￯　-〿]+')


def _strip_cjk(value: str) -> str:
    """Remove CJK characters and clean up leftover punctuation."""
    cleaned = _CJK_RE.sub("", value)
    return re.sub(r'\s*[；;：:]\s*$', "", cleaned).strip()


def _clean_values(obj):
    if isinstance(obj, dict):
        return {k: _clean_values(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_clean_values(i) for i in obj]
    if isinstance(obj, str):
        return _strip_cjk(obj)
    return obj


def _extract_json(text: str):
    # Strip markdown code fences if present
    text = re.sub(r"```(?:json)?", "", text).strip()
    match = re.search(r"(\[.*\]|\{.*\})", text, re.DOTALL)
    raw = json.loads(match.group(1) if match else text)
    return _clean_values(raw)


async def word_of_day(level: str, weak_topics: list, native_lang: str = "ru") -> dict:
    from bot.texts.strings import LANG_FULL, ai_lang_instruction
    lang_name = LANG_FULL.get(native_lang, "Russian")
    li = ai_lang_instruction(native_lang)
    topics_hint = f" Focus on topics: {', '.join(weak_topics[:3])}." if weak_topics else ""
    prompt = (
        f"Give me one useful English word for a {level} level learner.{topics_hint} "
        f"Return ONLY valid JSON, no markdown, no explanation.\n"
        f"All non-English fields must be in {lang_name} only — no other languages.\n"
        f'{{"word": "...", "transcription": "...", "translation": "translation {li}", "example": "English example sentence", "example_ru": "example translation {li}", "tip": "learning tip {li}"}}\n'
    )
    return _extract_json(await _call_ai(prompt))


async def phrase_of_day(level: str, native_lang: str = "ru") -> dict:
    from bot.texts.strings import LANG_FULL, ai_lang_instruction
    lang_name = LANG_FULL.get(native_lang, "Russian")
    li = ai_lang_instruction(native_lang)
    prompt = (
        f"Give me one interesting English idiom or phrasal verb for a {level} level learner. "
        f"Return ONLY valid JSON, no markdown, no explanation.\n"
        f"All non-English fields must be in {lang_name} only — no other languages.\n"
        f'{{"phrase": "...", "meaning": "meaning {li}", "example": "...", "russian": "translation {li}"}}'
    )
    return _extract_json(await _call_ai(prompt))


async def daily_quiz(level: str, weak_topics: list, native_lang: str = "ru") -> list:
    from bot.texts.strings import ai_lang_instruction
    li = ai_lang_instruction(native_lang)
    topics_hint = f" Focus on: {', '.join(weak_topics[:3])}." if weak_topics else ""
    prompt = (
        f"Create 5 multiple-choice English questions for level {level}.{topics_hint} "
        "Mix grammar and vocabulary. Each question must have exactly 4 answer choices. "
        f"Questions and answer choices must be in English only. "
        f"explanation must be {li} — 1-2 sentences why the correct answer is right. "
        "Return ONLY a valid JSON array, no markdown:\n"
        f'[{{"q": "question text", "choices": ["A", "B", "C", "D"], "correct": 0, "explanation": "explanation {li}"}}, ...]\n'
        "correct is the 0-based index of the right answer."
    )
    questions = _extract_json(await _call_ai(prompt))
    return questions[:5]
