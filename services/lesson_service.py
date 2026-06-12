import json

from httpx import AsyncClient

from core.config import settings
from bot.texts.strings import LANG_FULL

LESSON_PROMPT = """You are an English teacher creating a focused mini-lesson on a specific grammar/vocabulary topic for a student at level {level}.

Topic: "{topic}"

The student's native language is {lang_name}. ALL explanations, theory, hints, translations and feedback must be written in {lang_name} (the "ru" JSON key always holds the {lang_name} translation).

Generate a structured JSON lesson with:
- short theory in {lang_name} (2-4 sentences explaining the rule)
- formula or pattern (1 line, e.g. "have/has + V3")
- 2 example sentences in English with {lang_name} translation
- exactly 5 exercises mixing 3 types:
  - "fill": fill-in-the-blank (English sentence with ___)
  - "choice": multiple choice (4 options)
  - "translate": translate {lang_name} to English

STRICT RULES for exercises:
1. Difficulty MUST match level {level}. For B1+ use complex grammar structures, not basic vocabulary like colors or common nouns.
2. For "fill" type: the prompt MUST NOT contain the answer, its translation, or any part of the answer word. The blank (___)  must replace a grammar element (auxiliary verb, preposition, tense form, article) — not just a random noun. Hints should explain the GRAMMAR RULE, not translate the missing word.
3. For "choice" type: all 4 options must be plausible — wrong options should be common grammar mistakes, not obviously incorrect words.
4. For "translate" type: use sentences that require applying the topic's grammar rule, not simple word substitution.
5. NEVER put the answer or a translation hint inside the prompt text itself (e.g. never write "I see a ___ (flower)" or "_lowr_").

HINT RULES (CRITICAL — these are read by the student BEFORE answering):
- The hint MUST be a conceptual nudge about WHICH rule to apply — NOT a giveaway of the answer.
- ❌ BAD: "В отрицаниях с There are/aren't используем any" (literally reveals the answer word "any")
- ❌ BAD: "computer — единственное число, используй There is" (reveals "There is")
- ❌ BAD: "yet ставится в конец" (if answer contains "yet")
- ✅ GOOD: "Подумай, какое местоимение / квантификатор подходит для отрицания"
- ✅ GOOD: "Какая форма There is/are подойдёт для единственного числа?"
- ✅ GOOD: "Где обычно стоят наречия завершения времени?"
- Hint must point to the RULE / CATEGORY, not name the specific word in the answer.
- Hint can name a category like "вспомогательный глагол" or "артикль" but NEVER the actual word from the answer.
- Keep hints 1 short sentence, max 10 words.

Return ONLY valid JSON, no markdown, no other text:

{{
  "theory": "Краткое объяснение правила на русском.",
  "formula": "have/has + V3",
  "examples": [
    {{"en": "I have lived here for 5 years.", "ru": "Я живу здесь 5 лет."}},
    {{"en": "She has never been to Japan.", "ru": "Она никогда не была в Японии."}}
  ],
  "exercises": [
    {{"type": "fill", "prompt": "I ___ never been to Paris.", "answer": "have", "hint": "Какой вспомогательный глагол для I/you/we/they?"}},
    {{"type": "choice", "prompt": "She ___ in London since 2020.", "options": ["lives", "has lived", "lived", "is living"], "correct": 1, "hint": "Маркер времени намекает на конкретное время"}},
    {{"type": "translate", "prompt": "Я ещё не закончил работу", "answer": "I haven't finished the work yet", "hint": "Подумай о позиции наречия и форме отрицания"}},
    ...
  ]
}}

Exercises must be at level {level} difficulty and laser-focused on the grammar/vocabulary rule of the topic."""


COURSE_FINAL_QUIZ_PROMPT = """You are an English teacher building a FINAL QUIZ that covers an entire course at level {level}.

The student's native language is {lang_name}. All hints and "translate" prompts must be in {lang_name}.

Course title: "{course_title}"
Course topics (these were the lessons taught in order):
{topics_block}

Generate ONE comprehensive final quiz of EXACTLY 10 exercises that tests the student on ALL course topics combined. Mix exercise types:
- ~4 "choice" (4 options)
- ~3 "fill" (fill-in-the-blank — the blank must replace a grammar element, never a noun)
- ~3 "translate" ({lang_name}→En)

STRICT rules:
1. EVERY topic from the list above must be represented by at least 1 exercise.
2. Difficulty matches level {level}.
3. Hints must point to the RULE/CATEGORY, never reveal the answer word.
4. For "fill": never put the answer or its translation in the prompt.
5. For "choice": all 4 options must be plausible — wrong options should be common mistakes.

Return ONLY valid JSON, no markdown:

{{
  "exercises": [
    {{"type": "choice", "prompt": "...", "options": ["a","b","c","d"], "correct": 1, "hint": "..."}},
    {{"type": "fill", "prompt": "I ___ never been there.", "answer": "have", "hint": "Какой вспомогательный глагол для I/you/we/they?"}},
    {{"type": "translate", "prompt": "Я ещё не закончил.", "answer": "I haven't finished yet", "hint": "Подумай о позиции наречия."}},
    ...
  ]
}}

Total: exactly 10 exercises."""


CHECK_LESSON_ANSWER_PROMPT = """You are checking a student's answer to an English grammar exercise. The student is being graded on grammar completeness, not just on the topic-specific part.

Reply with valid JSON only, no other text:
{"correct": true/false, "feedback": "short Russian feedback, 1 sentence"}

Mark "correct": true ONLY if the answer is a GRAMMATICALLY COMPLETE and natural English sentence/phrase that conveys the intended meaning. Minor typos and punctuation can be ignored — but the core structure must be right.

Mark "correct": false in ALL these cases:
- Missing verb (especially forms of "to be": is/are/was/were/am)
- Missing required article (a/an/the) when the structure demands it
- Wrong word order
- Missing subject when required
- Telegraphic / broken English (e.g. "book stay on table" instead of "the book is on the table")
- Word-by-word literal translation that breaks English grammar
- Wrong tense for the context

For "correct": false the feedback MUST briefly state what's missing or wrong (e.g. "Пропущен артикль 'the' и глагол 'is'", "Нет подлежащего", "Неправильный порядок слов").
For "correct": true the feedback is optional, max 1 short phrase confirming correctness.

Examples:
- Expected "The book is on the table", got "book stay on table" → {"correct": false, "feedback": "Пропущены 'the' и 'is', неверный глагол."}
- Expected "I have lived here for 5 years", got "I've lived here 5 years" → {"correct": true, "feedback": ""}
- Expected "She doesn't speak French", got "She no speak French" → {"correct": false, "feedback": "Нужен вспомогательный глагол 'doesn't'."}"""


async def generate_lesson(topic: str, level: str, use_pro: bool = False, native_lang: str = "ru") -> dict | None:
    lang_name = LANG_FULL.get(native_lang, "Russian")
    system = LESSON_PROMPT.format(topic=topic, level=level, lang_name=lang_name)
    model = settings.OPENROUTER_MODEL_PRO if use_pro else settings.OPENROUTER_MODEL_FREE
    try:
        async with AsyncClient(base_url=settings.OPENROUTER_BASE_URL) as client:
            response = await client.post(
                "/chat/completions",
                headers={"Authorization": f"Bearer {settings.OPENROUTER_API_KEY}"},
                json={
                    "model": model,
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


async def generate_course_final_quiz(
    course_title: str, topics: list[str], level: str, use_pro: bool = False, native_lang: str = "ru",
) -> dict | None:
    """Generate a 10-question final quiz covering all course topics."""
    topics_block = "\n".join(f"- {t}" for t in topics)
    system = COURSE_FINAL_QUIZ_PROMPT.format(
        level=level, course_title=course_title, topics_block=topics_block,
        lang_name=LANG_FULL.get(native_lang, "Russian"),
    )
    model = settings.OPENROUTER_MODEL_PRO if use_pro else settings.OPENROUTER_MODEL_FREE
    try:
        async with AsyncClient(base_url=settings.OPENROUTER_BASE_URL) as client:
            response = await client.post(
                "/chat/completions",
                headers={"Authorization": f"Bearer {settings.OPENROUTER_API_KEY}"},
                json={
                    "model": model,
                    "messages": [
                        {"role": "system", "content": system},
                        {"role": "user", "content": f"Generate the final quiz for course «{course_title}»."},
                    ],
                },
                timeout=60,
            )
            response.raise_for_status()
        raw = response.json()["choices"][0]["message"]["content"].strip()
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
        data = json.loads(raw)
        if not isinstance(data.get("exercises"), list) or len(data["exercises"]) < 6:
            return None
        return data
    except Exception:
        return None


async def check_lesson_answer(
    prompt: str,
    expected: str,
    user_answer: str,
    topic: str,
    native_lang: str = "ru",
) -> tuple[bool, str]:
    """Проверка ответа на упражнение. Сначала exact-match, потом AI."""
    norm = lambda s: " ".join(s.strip().lower().split()).rstrip(".,!?")
    if norm(user_answer) == norm(expected):
        return True, "Точно!"

    lang_name = LANG_FULL.get(native_lang, "Russian")
    user_content = (
        f"Topic: {topic}\n"
        f"Exercise: {prompt}\n"
        f"Expected answer: {expected}\n"
        f"Student answered: {user_answer}\n"
        f"Write the feedback in {lang_name}."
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
