import json

from httpx import AsyncClient

from core.config import settings

LESSON_PROMPT = """You are an English teacher creating a focused mini-lesson on a specific grammar/vocabulary topic for a student at level {level}.

Topic: "{topic}"

Generate a structured JSON lesson with:
- short theory in Russian (2-4 sentences explaining the rule)
- formula or pattern (1 line, e.g. "have/has + V3")
- 2 example sentences in English with Russian translation
- exactly 5 exercises mixing 3 types:
  - "fill": fill-in-the-blank (English sentence with ___)
  - "choice": multiple choice (4 options)
  - "translate": translate Russian to English

Return ONLY valid JSON, no markdown, no other text:

{{
  "theory": "Краткое объяснение правила на русском.",
  "formula": "have/has + V3",
  "examples": [
    {{"en": "I have lived here for 5 years.", "ru": "Я живу здесь 5 лет."}},
    {{"en": "She has never been to Japan.", "ru": "Она никогда не была в Японии."}}
  ],
  "exercises": [
    {{"type": "fill", "prompt": "I ___ never been to Paris.", "answer": "have", "hint": "Present Perfect с I"}},
    {{"type": "choice", "prompt": "She ___ in London since 2020.", "options": ["lives", "has lived", "lived", "is living"], "correct": 1, "hint": "since + Present Perfect"}},
    {{"type": "translate", "prompt": "Я ещё не закончил работу", "answer": "I haven't finished the work yet", "hint": "yet = ещё не"}},
    ...
  ]
}}

Exercises must be at level {level} difficulty and laser-focused on the topic. Hints in Russian, brief."""


CHECK_LESSON_ANSWER_PROMPT = """You are checking a student's answer to an English exercise.

Reply with valid JSON only, no other text:
{{"correct": true/false, "feedback": "short Russian feedback, 1 sentence"}}

Be LENIENT:
- Accept minor typos, capitalization, punctuation
- Accept contractions (don't = do not)
- Accept different valid grammar forms
- Accept missing/extra articles if meaning is preserved

REJECT only if the answer has WRONG grammar/meaning for the target topic."""


async def generate_lesson(topic: str, level: str) -> dict | None:
    system = LESSON_PROMPT.format(topic=topic, level=level)
    try:
        async with AsyncClient(base_url=settings.OPENROUTER_BASE_URL) as client:
            response = await client.post(
                "/chat/completions",
                headers={"Authorization": f"Bearer {settings.OPENROUTER_API_KEY}"},
                json={
                    "model": settings.OPENROUTER_MODEL_FREE,
                    "messages": [
                        {"role": "system", "content": system},
                        {"role": "user", "content": f"Generate the lesson on: {topic}"},
                    ],
                },
                timeout=45,
            )
            response.raise_for_status()
        raw = response.json()["choices"][0]["message"]["content"].strip()
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
        data = json.loads(raw)
        # Валидация структуры
        if not isinstance(data.get("exercises"), list) or len(data["exercises"]) < 3:
            return None
        return data
    except Exception:
        return None


async def check_lesson_answer(
    prompt: str,
    expected: str,
    user_answer: str,
    topic: str,
) -> tuple[bool, str]:
    """Проверка ответа на упражнение. Сначала exact-match, потом AI."""
    norm = lambda s: " ".join(s.strip().lower().split()).rstrip(".,!?")
    if norm(user_answer) == norm(expected):
        return True, "Точно!"

    user_content = (
        f"Topic: {topic}\n"
        f"Exercise: {prompt}\n"
        f"Expected answer: {expected}\n"
        f"Student answered: {user_answer}"
    )
    try:
        async with AsyncClient(base_url=settings.OPENROUTER_BASE_URL) as client:
            response = await client.post(
                "/chat/completions",
                headers={"Authorization": f"Bearer {settings.OPENROUTER_API_KEY}"},
                json={
                    "model": settings.OPENROUTER_MODEL_FREE,
                    "messages": [
                        {"role": "system", "content": CHECK_LESSON_ANSWER_PROMPT},
                        {"role": "user", "content": user_content},
                    ],
                },
                timeout=15,
            )
            response.raise_for_status()
        raw = response.json()["choices"][0]["message"]["content"].strip()
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
        data = json.loads(raw)
        return bool(data.get("correct")), str(data.get("feedback", ""))
    except Exception:
        return False, f"Правильный ответ: <b>{expected}</b>"
