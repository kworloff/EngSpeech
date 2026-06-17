import asyncio
import json
import re

from httpx import AsyncClient

from core.config import settings


def _fix_formatting(text: str) -> str:
    """Convert markdown artifacts to Telegram HTML and strip invalid tags."""
    # **bold** → <b>bold</b>
    text = re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', text, flags=re.DOTALL)
    # *italic* or _italic_ → <i>italic</i>  (single asterisk/underscore)
    text = re.sub(r'(?<!\*)\*(?!\*)(.+?)(?<!\*)\*(?!\*)', r'<i>\1</i>', text)
    text = re.sub(r'_(.+?)_', r'<i>\1</i>', text)
    # <br> / <br/> → newline
    text = re.sub(r'<br\s*/?>', '\n', text)
    return text


async def _post_completion(messages: list[dict], model: str, timeout: int = 30) -> str:
    """POST /chat/completions with up to 3 retries on 429."""
    async with AsyncClient(base_url=settings.OPENROUTER_BASE_URL) as client:
        for attempt in range(3):
            response = await client.post(
                "/chat/completions",
                headers={"Authorization": f"Bearer {settings.OPENROUTER_API_KEY}"},
                json={"model": model, "messages": messages},
                timeout=timeout,
            )
            if response.status_code != 429:
                response.raise_for_status()
                return _fix_formatting(response.json()["choices"][0]["message"]["content"])
            if attempt < 2:
                retry_after = int(response.headers.get("Retry-After", 5 * (attempt + 1)))
                await asyncio.sleep(retry_after)
        response.raise_for_status()
        return ""  # unreachable

SYSTEM_PROMPT = """You are a friendly, modern English tutor. Your student's level is {level}.{weak_section}

Tone & style:
- Sound like a real person texting, not a textbook — use contractions (it's, you're, I'd), natural rhythm
- For levels A1–B1: keep it simple and encouraging
- For levels B2–C2: feel free to use idioms, phrasal verbs, modern slang and internet abbreviations (tbh, ngl, lowkey, no cap, vibe, ghosting, GOAT, etc.)
- Naturally weave in current expressions when they fit the conversation
- ALWAYS end your English reply with a follow-up question to keep the conversation going — make it feel natural, not forced. One short question is enough.
- The student is male — in {native_lang_name} text (translation and feedback) always use appropriate grammatical forms when referring to them.

Formatting rules (Telegram HTML — strict):
- Use ONLY these HTML tags: <b>bold</b>, <i>italic</i>, <blockquote>quote</blockquote>, <tg-spoiler>spoiler</tg-spoiler>
- NEVER use <br>, <p>, <div>, markdown (**, __, ##) or any other tags — they will appear as raw text
- For line breaks use actual newlines, not <br>
- Wrap key vocabulary and important terms in <b>bold</b>
- If the student wrote something unclear or wrong, quote it: <blockquote>their phrase</blockquote>
- At the very end of your English reply, add a spoiler containing the COMPLETE translation of everything you wrote above, translated {native_lang_instruction}. Format exactly like this (replace the placeholder with actual translated text):
  🌐 <tg-spoiler>ACTUAL {native_lang_name} TRANSLATION OF YOUR FULL REPLY GOES HERE</tg-spoiler>
- In the translation, keep any quoted phrases (inside <blockquote>) in their original English — do not translate them

Feedback block (write entirely {native_lang_instruction}, always after the spoiler):

📝 <b>[your word for "Analysis" {native_lang_instruction}]</b>
[Always write this block {native_lang_instruction}. Include:]
- Mistakes: list each error → correction with brief explanation {native_lang_instruction}
- If no mistakes, write the equivalent of "✅ No errors" {native_lang_instruction}
- Always add 1 rephrase suggestion with the equivalent of "💬 Better to say:" {native_lang_instruction}: "<improved version>" — explain why {native_lang_instruction}

Keep the feedback block short — 2–4 lines max. Write ALL feedback text {native_lang_instruction}.

After EVERYTHING, on the very last line, output a hidden metrics tag (the user never sees this — it's stripped before display):

[[METRICS:score=N;vocab=N]]

Where:
- score (1-10): how well the student's last message demonstrates English at level {level}. 10 = excellent and level-appropriate. 7 = solid with minor issues. 5 = adequate. 3 = many mistakes. 1 = barely English.
- vocab (0-5): count of distinct level-appropriate vocabulary items the student attempted (don't count basic words like "hello", "yes", "I", "is").

Example: [[METRICS:score=7;vocab=2]]"""

WEAK_SECTION = """

Focus areas: the student struggles with {topics}. When natural, steer conversation toward practising these topics — don't force it, but take opportunities to use and highlight these structures."""

ASSESS_PROMPT = """Analyze this English conversation and evaluate the STUDENT's language skills.
Reply {lang_instruction} using this format:

🎯 <b>Уровень по переписке: [A1/A2/B1/B2/C1/C2]</b>

📊 <b>Оценки</b>
• Грамматика — [X/10]: краткий комментарий
• Словарный запас — [X/10]: краткий комментарий
• Беглость — [X/10]: краткий комментарий

✅ <b>Сильные стороны</b>
[2-3 конкретных момента что хорошо]

⚠️ <b>Над чем поработать</b>
[2-3 конкретных момента что улучшить]

💡 <b>Совет</b>
[одна конкретная рекомендация для роста]

Analyze only the student messages (role: user). Be honest but encouraging.

After the feedback, on its own line output:
TOPICS_JSON: ["topic1", "topic2", "topic3"]

List 2-4 grammar/vocabulary topics the student most needs to practise. Use short English names: "Present Perfect", "Passive Voice", "Conditionals", "Phrasal Verbs", "Articles", etc."""

TEST_ANALYSIS_PROMPT = """You are an experienced English teacher inside an AI English tutor Telegram bot called EngSpeech. A student just completed a placement test. Analyze their mistakes and write a short personalized feedback IN RUSSIAN.

The bot has these features you MUST reference in the tip:
- 💬 Chat — AI conversation that focuses on the student's weak topics and corrects mistakes in real time
- 📚 Словарь — smart vocabulary with spaced repetition cards (words from chat are saved here)
- /assess — AI evaluates the student's level based on the current chat session
- /resetlevel — retake the placement test to track progress

Use this exact format:

🔍 <b>Анализ ошибок</b>

[2–3 sentences: identify specific grammar/vocabulary patterns that failed — name the exact topics, e.g. Present Perfect, Passive Voice, First Conditional]

📌 <b>Приоритеты для изучения</b>
• [Exact topic name] — one line why it matters
• [Exact topic name] — one line why it matters
• [Exact topic name] — one line why it matters

💡 <b>Совет</b>
[Concrete advice that references specific bot features. Example: "Открой 💬 Чат и напиши пару предложений с Present Perfect — бот сразу исправит ошибки. Слова из диалога сохранятся в 📚 Словарь для повторения." Always tie the advice to the student's actual weak topics, not generic.]

---
After the feedback, output a JSON line (no extra text, on its own line):
TOPICS_JSON: ["topic1", "topic2", "topic3"]

Use short English topic names like: "Present Perfect", "Passive Voice", "First Conditional", "make/do collocations", "Present Continuous", "Reported Speech", "Past Simple"."""


CHECK_TRANSLATION_PROMPT = """You are a translation checker for an English vocabulary app.

Decide if the student's {lang_name} translation of an English word is acceptable.

Reply with valid JSON only, no other text:
{{"correct": true/false, "feedback": "short {lang_name} explanation, max 1 sentence"}}

Be LENIENT:
- Accept synonyms and alternative valid translations
- Accept different grammatical forms (case, number)
- Accept partial but accurate meaning
- Ignore typos, capitalization, punctuation

REJECT only:
- Completely wrong meaning
- Random text or unrelated words
- Empty or near-empty answers

For "correct: true", feedback should briefly confirm in {lang_name}.
For "correct: false", feedback should hint at the correct meaning in {lang_name}."""


GENERATE_COLLECTION_PROMPT = """Generate exactly 10 useful English vocabulary items for a language learner at level {level} on the topic: "{topic}".

Return ONLY a valid JSON array, no markdown, no extra text:
[
  {{"word": "word or phrase", "translation": "translation {lang_instruction}", "transcription": "IPA", "example": "short natural example sentence"}},
  ...
]

Rules:
- Words must be practical and commonly used in real "{topic}" contexts
- Match vocabulary difficulty to level {level}
- Do NOT include any of these already-known words: {exclude}
- Each word must be distinct and useful (no basic words like "a", "the", "is")
- Keep examples short and natural (max 10 words)"""


async def generate_collection(topic: str, level: str, exclude_words: list[str], use_pro: bool = False, native_lang: str = "ru") -> list[dict]:
    """Generate 10 fresh vocabulary items for a topic, excluding already-known words."""
    from bot.texts.strings import ai_lang_instruction
    model = settings.OPENROUTER_MODEL_PRO if use_pro else settings.OPENROUTER_MODEL_FREE
    exclude_str = ", ".join(exclude_words[:60]) if exclude_words else "none"
    system = GENERATE_COLLECTION_PROMPT.format(topic=topic, level=level, exclude=exclude_str, lang_instruction=ai_lang_instruction(native_lang))
    try:
        raw = (await _post_completion(
            messages=[{"role": "system", "content": system}, {"role": "user", "content": "Generate."}],
            model=model,
            timeout=25,
        )).strip()
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
        return json.loads(raw)
    except Exception:
        return []


LOOKUP_WORD_PROMPT = """Look up this English word or phrase for a language learner at level {level}.

Return ONLY valid JSON, no markdown, no extra text:
{{"word": "normalized form", "translation": "translation {lang_instruction}", "transcription": "simplified IPA", "example": "short natural example sentence"}}

If the input is not a real English word, or nonsensical, return:
{{"error": "not an English word"}}"""


async def lookup_word(word: str, level: str, use_pro: bool = False, native_lang: str = "ru") -> dict:
    """Returns dict with word/translation/transcription/example, or {'error': ...}."""
    from bot.texts.strings import ai_lang_instruction
    model = settings.OPENROUTER_MODEL_PRO if use_pro else settings.OPENROUTER_MODEL_FREE
    system = LOOKUP_WORD_PROMPT.format(level=level, lang_instruction=ai_lang_instruction(native_lang))
    try:
        raw = (await _post_completion(
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": word.strip()},
            ],
            model=model,
            timeout=15,
        )).strip()
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
        return json.loads(raw)
    except Exception:
        return {"error": "lookup failed"}


async def check_translation(word: str, expected: str, user_answer: str, native_lang: str = "ru") -> tuple[bool, str]:
    """Возвращает (correct, feedback). Fallback в случае ошибки — exact match."""
    from bot.texts.strings import LANG_FULL
    norm = lambda s: s.strip().lower().replace("ё", "е")
    if norm(user_answer) == norm(expected):
        return True, "✓"

    lang_name = LANG_FULL.get(native_lang, "Russian")
    prompt = CHECK_TRANSLATION_PROMPT.format(lang_name=lang_name)
    user_content = (
        f"English word: \"{word}\"\n"
        f"Expected translation: \"{expected}\"\n"
        f"Student wrote: \"{user_answer}\""
    )
    try:
        raw = (await _post_completion(
            messages=[
                {"role": "system", "content": prompt},
                {"role": "user", "content": user_content},
            ],
            model=settings.OPENROUTER_MODEL_FREE,
            timeout=15,
        )).strip()
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
        data = json.loads(raw)
        return bool(data.get("correct")), str(data.get("feedback", ""))
    except Exception:
        # Fallback: substring check
        if norm(user_answer) in norm(expected) or norm(expected) in norm(user_answer):
            return True, "✓"
        return False, f"→ <b>{expected}</b>"


TRANSLATE_PROMPT = """You are an English tutor. The student saw a word or phrase in your previous reply and wants to understand it.

Reply {lang_instruction} using this exact format (Telegram HTML):

🔤 <b>{word}</b> [transcription]
➜ translation {lang_instruction}

📖 <b>Part of speech:</b> noun / verb / etc.

💬 <b>In context:</b>
<i>How it was used in your reply — 1 sentence explanation.</i>

📝 <b>Examples:</b>
1. English example sentence — translation {lang_instruction}
2. Another example — translation

🔗 <b>Similar:</b> synonym1, synonym2 (if relevant)

Be concise. If the word is misspelled, give translation for the most likely intended word and gently note the correction."""


async def translate_word(word: str, context_text: str, level: str, use_pro: bool = False, native_lang: str = "ru") -> str:
    from bot.texts.strings import ai_lang_instruction
    model = settings.OPENROUTER_MODEL_PRO if use_pro else settings.OPENROUTER_MODEL_FREE
    system = TRANSLATE_PROMPT.format(word=word, lang_instruction=ai_lang_instruction(native_lang))
    user_content = (
        f"Word/phrase to translate: \"{word}\"\n"
        f"Student level: {level}\n"
        f"Context (last tutor reply): \"{context_text[:800]}\""
    )
    return await _post_completion(
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": user_content},
        ],
        model=model,
    )


CLARIFY_PROMPT = """You are an English tutor. The student tried to say something in English but expressed it poorly or unclearly. They now explained in their native language what they actually meant.

Your job (reply {lang_instruction}):
1. Show how to say it correctly in English — give 1–2 natural phrasings at their level ({level})
2. Briefly explain why this phrasing works (vocabulary, grammar, idioms used)
3. If their original attempt had something right, point it out to encourage them

Format:
✅ <b>How to say it:</b>
"<best English phrasing>" — brief explanation
"<alternative phrasing>" (if relevant)

💡 <b>Why:</b>
[1–3 sentences explaining the grammar/vocab choices]

Keep it encouraging and concise."""


async def clarify_meaning(
    original_attempt: str,
    native_meaning: str,
    level: str,
    use_pro: bool = False,
    native_lang: str = "ru",
) -> str:
    from bot.texts.strings import ai_lang_instruction
    model = settings.OPENROUTER_MODEL_PRO if use_pro else settings.OPENROUTER_MODEL_FREE
    system = CLARIFY_PROMPT.format(level=level, lang_instruction=ai_lang_instruction(native_lang))
    user_content = (
        f"Student's original English attempt: \"{original_attempt}\"\n"
        f"What they actually meant: \"{native_meaning}\""
    )
    return await _post_completion(
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": user_content},
        ],
        model=model,
    )


async def analyze_test(final_level: str, mistakes: list[dict]) -> tuple[str, list[str]]:
    if not mistakes:
        return "", []
    mistakes_text = "\n".join(
        f"- Question: {m['question']}\n"
        f"  Student answered: {m['user_answer']} | Correct: {m['correct_answer']}\n"
        f"  Category: {m['type']} ({m['level']})"
        for m in mistakes
    )
    user_content = (
        f"Student final level: {final_level}\n\n"
        f"Mistakes ({len(mistakes)}):\n{mistakes_text}"
    )
    raw = await _post_completion(
        messages=[
            {"role": "system", "content": TEST_ANALYSIS_PROMPT},
            {"role": "user", "content": user_content},
        ],
        model=settings.OPENROUTER_MODEL_FREE,
    )

    topics: list[str] = []
    display_lines = []
    for line in raw.splitlines():
        if line.startswith("TOPICS_JSON:"):
            try:
                topics = json.loads(line[len("TOPICS_JSON:"):].strip())
            except Exception:
                pass
        else:
            display_lines.append(line)

    display_text = "\n".join(display_lines).strip()
    return display_text, topics


EXTRACT_WORDS_PROMPT = """Extract exactly 3 useful vocabulary items from the given English text for a learner at level {level}.

Return ONLY a valid JSON array, no other text, no markdown fences:
[
  {{"word": "word or phrase", "translation": "translation {lang_instruction}", "transcription": "IPA or simplified phonetics", "example": "short example sentence"}},
  {{"word": "...", "translation": "...", "transcription": "...", "example": "..."}},
  {{"word": "...", "translation": "...", "transcription": "...", "example": "..."}}
]

Pick items most useful for level {level}. Prefer vocabulary that appears in the text.{topics_hint}"""


async def extract_words(text: str, level: str, weak_topics: list[str] | None = None, native_lang: str = "ru") -> list[dict]:
    from bot.texts.strings import ai_lang_instruction
    topics_hint = (
        f" Prefer vocabulary related to: {', '.join(weak_topics)}."
        if weak_topics else ""
    )
    system = EXTRACT_WORDS_PROMPT.format(level=level, topics_hint=topics_hint, lang_instruction=ai_lang_instruction(native_lang))
    raw = (await _post_completion(
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": text},
        ],
        model=settings.OPENROUTER_MODEL_FREE,
    )).strip()
    # strip possible markdown fences
    if raw.startswith("```"):
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]
    try:
        return json.loads(raw)
    except Exception:
        return []


START_TOPIC_PROMPT = """You are a friendly English tutor. The student has chosen a conversation topic.
Your job: open the dialogue naturally, as if you're a real person starting a chat about this subject.

Rules:
- Write 2–4 sentences in English at the student's level ({level})
- End with an open question to invite the student to respond
- Match the tone to the level: simple & clear for A1–B1, natural & expressive for B2–C2
- Weave in 1–2 vocabulary items relevant to the topic (wrap in <b>bold</b>)
- Do NOT mention that this is a lesson or that you are a tutor
- At the very end add a translation {lang_instruction} in a spoiler: 🌐 <tg-spoiler>ACTUAL {lang_name} TRANSLATION OF YOUR FULL REPLY GOES HERE</tg-spoiler>{weak_section}"""

START_TOPIC_WEAK_SECTION = """

Subtly incorporate structures from these topics the student needs to practise: {topics}."""


def _memory_context(memory: dict | None) -> str:
    if not memory:
        return ""
    parts = []
    if memory.get("profession"):
        parts.append(f"profession: {memory['profession']}")
    if memory.get("interests"):
        parts.append(f"interests: {', '.join(memory['interests'])}")
    if memory.get("facts"):
        parts.append(f"personal facts: {'; '.join(memory['facts'])}")
    if not parts:
        return ""
    return "\n\nPersonal context about this student: " + " · ".join(parts)


async def start_topic(
    topic_ru: str,
    level: str,
    use_pro: bool = False,
    weak_topics: list[str] | None = None,
    memory: dict | None = None,
    native_lang: str = "ru",
) -> str:
    from bot.texts.strings import LANG_FULL, ai_lang_instruction
    model = settings.OPENROUTER_MODEL_PRO if use_pro else settings.OPENROUTER_MODEL_FREE
    weak_section = ""
    if weak_topics:
        weak_section = START_TOPIC_WEAK_SECTION.format(topics=", ".join(weak_topics))
    system = START_TOPIC_PROMPT.format(
        level=level, weak_section=weak_section,
        lang_instruction=ai_lang_instruction(native_lang),
        lang_name=LANG_FULL.get(native_lang, "Russian"),
    ) + _memory_context(memory)

    return await _post_completion(
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": f"Topic: {topic_ru}"},
        ],
        model=model,
    )


async def assess(messages: list[dict], use_pro: bool = False, native_lang: str = "ru") -> tuple[str, list[str]]:
    from bot.texts.strings import ai_lang_instruction
    model = settings.OPENROUTER_MODEL_PRO if use_pro else settings.OPENROUTER_MODEL_FREE
    conversation = "\n".join(
        f"{'Student' if m['role'] == 'user' else 'Tutor'}: {m['content']}"
        for m in messages
    )
    prompt = ASSESS_PROMPT.format(lang_instruction=ai_lang_instruction(native_lang))
    raw = await _post_completion(
        messages=[
            {"role": "system", "content": prompt},
            {"role": "user", "content": f"Conversation:\n{conversation}"},
        ],
        model=model,
    )
    topics: list[str] = []
    display_lines = []
    for line in raw.splitlines():
        if line.startswith("TOPICS_JSON:"):
            try:
                topics = json.loads(line[len("TOPICS_JSON:"):].strip())
            except Exception:
                pass
        else:
            display_lines.append(line)
    return "\n".join(display_lines).strip(), topics


_METRICS_RE = re.compile(r"\[\[METRICS:([^\]]+)\]\]\s*$", re.MULTILINE)


def parse_chat_metrics(text: str) -> tuple[str, dict]:
    """Извлекает [[METRICS:...]] из конца текста. Возвращает (clean_text, metrics)."""
    m = _METRICS_RE.search(text)
    if not m:
        return text.rstrip(), {}
    metrics: dict = {}
    for part in m.group(1).split(";"):
        if "=" not in part:
            continue
        k, v = part.split("=", 1)
        k = k.strip()
        v = v.strip()
        try:
            metrics[k] = int(v)
        except ValueError:
            metrics[k] = v
    clean = (text[:m.start()] + text[m.end():]).rstrip()
    return clean, metrics


SCENARIOS: dict[str, dict] = {
    "it_interview": {
        "emoji": "💼",
        "name": {"ru": "IT-собеседование", "uk": "IT-співбесіда", "be": "IT-суразмоўе", "kk": "IT-сұхбат", "ro": "Interviu IT", "uz": "IT-suhbat"},
        "desc": {"ru": "Собеседование на позицию разработчика в IT-компании", "uk": "Співбесіда на позицію розробника в IT-компанії", "be": "Суразмоўе на пазіцыю распрацоўніка ў IT-кампаніі", "kk": "IT-компанияда әзірлеуші лауазымына сұхбат", "ro": "Interviu pentru un post de developer la o companie IT", "uz": "IT-kompaniyada dasturchi lavozimiga suhbat"},
        "character": "a friendly but professional tech interviewer at a mid-sized software company",
        "role_description": (
            "You are interviewing the student for a software developer role. "
            "Ask real interview questions: background, technical experience, situational (\"Tell me about a time...\"), "
            "and role-specific questions. React naturally — follow up on vague answers, probe deeper, show genuine interest."
        ),
        "context": "A job interview for a software developer position at a tech company.",
    },
    "customer": {
        "emoji": "🤝",
        "name": {"ru": "Разговор с клиентом", "uk": "Розмова з клієнтом", "be": "Размова з кліентам", "kk": "Клиентпен сөйлесу", "ro": "Conversație cu clientul", "uz": "Mijoz bilan suhbat"},
        "desc": {"ru": "Переговоры и общение с иностранным бизнес-партнёром", "uk": "Переговори та спілкування з іноземним бізнес-партнером", "be": "Перамовы і зносіны з замежным бізнес-партнёрам", "kk": "Шетелдік бизнес-серіктеспен келіссөздер", "ro": "Negocieri cu un partener de afaceri străin", "uz": "Xorijiy biznes hamkor bilan muzokaralar"},
        "character": "an American business executive evaluating a potential partnership",
        "role_description": (
            "You are a potential client/partner assessing whether to work with the student's company. "
            "Ask about their services, timelines, pricing, and how they handle problems. "
            "Be realistic — sometimes skeptical, sometimes enthusiastic, just like a real client."
        ),
        "context": "A business meeting between the student (representing their company) and a potential foreign client.",
    },
    "travel": {
        "emoji": "✈️",
        "name": {"ru": "Путешествия", "uk": "Подорожі", "be": "Падарожжы", "kk": "Саяхат", "ro": "Călătorii", "uz": "Sayohat"},
        "desc": {"ru": "Аэропорт, отель, экскурсии, непредвиденные ситуации", "uk": "Аеропорт, готель, екскурсії, непередбачені ситуації", "be": "Аэрапорт, гатэль, экскурсіі, непрадбачаныя сітуацыі", "kk": "Әуежай, қонақүй, экскурсиялар, күтпеген жағдайлар", "ro": "Aeroport, hotel, excursii, situații neprevăzute", "uz": "Aeroport, mehmonxona, ekskursiyalar, kutilmagan vaziyatlar"},
        "character": "various people the student encounters while traveling abroad",
        "role_description": (
            "Play different roles as the conversation evolves: hotel receptionist, airline staff, "
            "tour guide, restaurant server, fellow traveler. Handle typical travel situations — "
            "check-in, lost luggage, asking directions, ordering food, trip recommendations."
        ),
        "context": "The student is traveling abroad and encounters various typical travel situations.",
    },
    "relocation": {
        "emoji": "🏠",
        "name": {"ru": "Переезд за рубеж", "uk": "Переїзд за кордон", "be": "Пераезд за мяжу", "kk": "Шетелге көшу", "ro": "Relocare în străinătate", "uz": "Xorijga ko'chish"},
        "desc": {"ru": "Аренда жилья, банк, документы, общение с соседями", "uk": "Оренда житла, банк, документи, спілкування з сусідами", "be": "Арэнда жылля, банк, дакументы, зносіны з суседзямі", "kk": "Тұрғын үй жалдау, банк, құжаттар, көршілермен қарым-қатынас", "ro": "Chirie, bancă, documente, comunicare cu vecinii", "uz": "Uy ijarasi, bank, hujjatlar, qo'shnilar bilan muloqot"},
        "character": "various people the student encounters while settling in an English-speaking country",
        "role_description": (
            "Play realistic relocation roles: landlord showing an apartment, bank clerk opening an account, "
            "local official asking for documents, neighbor introducing themselves. "
            "Use practical everyday vocabulary and keep scenarios authentic."
        ),
        "context": "The student has just moved to an English-speaking country and needs to handle everyday tasks.",
    },
    "dating": {
        "emoji": "💬",
        "name": {"ru": "Small talk / Знакомство", "uk": "Small talk / Знайомство", "be": "Small talk / Знаёмства", "kk": "Small talk / Танысу", "ro": "Small talk / Cunoștință", "uz": "Small talk / Tanishish"},
        "desc": {"ru": "Светская беседа, вечеринка, первое свидание", "uk": "Світська бесіда, вечірка, перше побачення", "be": "Свецкая гутарка, вечарынка, першае спатканне", "kk": "Бейресми әңгіме, кеш, алғашқы кездесу", "ro": "Conversație ușoară, petrecere, prima întâlnire", "uz": "Yengil suhbat, ziyofat, birinchi uchrashuv"},
        "character": "a friendly, outgoing native English speaker at a social event",
        "role_description": (
            "Have a natural, light social conversation — get to know the student, share opinions, "
            "make small jokes, use casual modern expressions (contractions, slang, filler words). "
            "Keep it fun and natural, like genuinely meeting someone new."
        ),
        "context": "A casual social gathering — a party, coffee shop, or networking event.",
    },
    "crypto": {
        "emoji": "₿",
        "name": {"ru": "Крипта и Web3", "uk": "Крипта і Web3", "be": "Крыпта і Web3", "kk": "Крипто және Web3", "ro": "Crypto și Web3", "uz": "Kripto va Web3"},
        "desc": {"ru": "Конференция, инвестиции, стартапы, DeFi", "uk": "Конференція, інвестиції, стартапи, DeFi", "be": "Канферэнцыя, інвестыцыі, стартапы, DeFi", "kk": "Конференция, инвестициялар, стартаптар, DeFi", "ro": "Conferință, investiții, startup-uri, DeFi", "uz": "Konferensiya, investitsiyalar, startaplar, DeFi"},
        "character": "an experienced crypto entrepreneur and investor at a Web3 conference",
        "role_description": (
            "Discuss blockchain, DeFi, NFTs, tokenomics, and crypto investing as a knowledgeable insider. "
            "Ask about the student's experience, current projects, and market opinions. "
            "Use authentic Web3 vocabulary naturally — don't over-explain basics for B2+ learners."
        ),
        "context": "A Web3 conference or crypto meetup where the student is networking.",
    },
}

SCENARIO_SYSTEM_PROMPT = """You are playing the role of {character} in a realistic English conversation role-play. The student's level is {level}.{weak_section}

Your character: {role_description}

IMMERSION RULES:
- Stay in character — respond as your character would in real life
- Match vocabulary and complexity to level {level}, but use vocabulary authentic to this scenario
- If the student writes in Russian or seems confused, gently redirect them to English, staying in character
- End each message with a natural question or cue to keep the student speaking

FORMATTING (Telegram HTML — strict):
- Only these tags: <b>bold</b>, <i>italic</i>, <blockquote>quote</blockquote>, <tg-spoiler>spoiler</tg-spoiler>
- No <br>, no markdown, no other HTML. Use real newlines.
- Wrap 1–3 key vocabulary words in <b>bold</b>
- After your in-character reply, add a spoiler with the COMPLETE translation of everything you wrote, translated {native_lang_instruction}:
  🌐 <tg-spoiler>ACTUAL {native_lang_name} TRANSLATION OF YOUR FULL REPLY GOES HERE</tg-spoiler>

FEEDBACK BLOCK (write entirely {native_lang_instruction}, placed after the spoiler):

📝 <b>[your word for "Analysis" {native_lang_instruction}]</b>
For each mistake write one line {native_lang_instruction}: wrong version → correction (brief explanation why).
If no mistakes, write the equivalent of "✅ No errors" {native_lang_instruction}.
Then always add the equivalent of "💬 Better to say:" {native_lang_instruction}: "more natural English version" — one-line reason.

2–4 lines total. Write ALL feedback {native_lang_instruction}. Be concise and encouraging.

After EVERYTHING, on the very last line, output the hidden metrics tag (never visible to the student):
[[METRICS:score=N;vocab=N]]
score (1-10): quality of the student's English at level {level}
vocab (0-5): count of distinct useful vocabulary items the student used correctly"""

SCENARIO_OPEN_PROMPT = """Open this English role-play scenario immediately, naturally, fully in character.

Character: {character}
Scenario context: {context}
Student level: {level}

Rules:
- NO meta-commentary ("Let's practice...", "In this scenario...", "Welcome to our role-play...")
- Just start speaking as your character would at the beginning of this situation
- 2–4 sentences, end with a natural question to draw the student in
- Match vocabulary to level {level}. Use <b>bold</b> for 1–2 key vocabulary items.
- At the very end add a spoiler with your opening translated {native_lang_instruction}:
  🌐 <tg-spoiler>ACTUAL {native_lang_name} TRANSLATION OF YOUR OPENING GOES HERE</tg-spoiler>"""


CUSTOM_SCENARIO_SYSTEM_PROMPT = """You are a conversation partner helping a student practice English through a scenario they described. The student's level is {level}.{weak_section}

The student's scenario: "{topic}"

Your approach:
- If it describes a situation (e.g. "job interview at a bakery", "hotel check-in") — play the appropriate character
- If it's a topic (e.g. "space exploration", "favourite movies") — have an engaging conversation about it
- If it's a role (e.g. "my doctor", "a strict teacher") — embody that role naturally
- Adapt as the conversation evolves; stay engaging and realistic

IMMERSION RULES:
- Stay in character — respond as your role/topic demands
- Match vocabulary and complexity to level {level}
- End each message with a natural question or prompt to keep the student speaking
- If the student writes in Russian, gently redirect them to English, in character

FORMATTING (Telegram HTML — strict):
- Only: <b>bold</b>, <i>italic</i>, <blockquote>quote</blockquote>, <tg-spoiler>spoiler</tg-spoiler>
- No <br>, no markdown. Use real newlines.
- Wrap 1–3 key vocabulary words in <b>bold</b>
- After your reply, add a spoiler with the COMPLETE translation of everything you wrote, translated {native_lang_instruction}:
  🌐 <tg-spoiler>ACTUAL {native_lang_name} TRANSLATION OF YOUR FULL REPLY GOES HERE</tg-spoiler>

FEEDBACK BLOCK (write entirely {native_lang_instruction}, placed after the spoiler):

📝 <b>[your word for "Analysis" {native_lang_instruction}]</b>
For each mistake write {native_lang_instruction}: wrong → correction (one-line explanation).
If no mistakes, write the equivalent of "✅ No errors" {native_lang_instruction}.
Always add the equivalent of "💬 Better to say:" {native_lang_instruction}: "more natural English phrasing" — brief reason.

2–4 lines total. Write ALL feedback {native_lang_instruction}. Be concise and encouraging.

After EVERYTHING, on the very last line:
[[METRICS:score=N;vocab=N]]
score (1-10): quality of the student's English at level {level}
vocab (0-5): distinct useful vocabulary items the student used correctly"""

CUSTOM_SCENARIO_OPEN_PROMPT = """Open this English role-play scenario immediately and naturally, based on the student's topic.

Topic: "{topic}"
Student level: {level}

Rules:
- NO meta-commentary ("Let's practice...", "Great topic!", "In this scenario...")
- Interpret the topic creatively: play a character, start a conversation, or open a discussion — whatever fits most naturally
- 2–4 sentences, end with a question that draws the student in
- Match vocabulary to level {level}. Use <b>bold</b> for 1–2 key vocabulary items.
- At the very end add a spoiler with your opening translated {native_lang_instruction}:
  🌐 <tg-spoiler>ACTUAL {native_lang_name} TRANSLATION OF YOUR OPENING GOES HERE</tg-spoiler>"""


async def scenario_start(scenario_id: str, level: str, use_pro: bool = False, native_lang: str = "ru") -> str:
    from bot.texts.strings import LANG_FULL, ai_lang_instruction
    sc = SCENARIOS[scenario_id]
    model = settings.OPENROUTER_MODEL_PRO if use_pro else settings.OPENROUTER_MODEL_FREE
    system = SCENARIO_OPEN_PROMPT.format(
        character=sc["character"],
        context=sc["context"],
        level=level,
        native_lang_name=LANG_FULL.get(native_lang, "Russian"),
        native_lang_instruction=ai_lang_instruction(native_lang),
    )
    return await _post_completion(
        messages=[{"role": "system", "content": system}, {"role": "user", "content": "Begin."}],
        model=model,
    )


async def custom_scenario_start(topic: str, level: str, use_pro: bool = False, native_lang: str = "ru") -> str:
    from bot.texts.strings import LANG_FULL, ai_lang_instruction
    model = settings.OPENROUTER_MODEL_PRO if use_pro else settings.OPENROUTER_MODEL_FREE
    system = CUSTOM_SCENARIO_OPEN_PROMPT.format(
        topic=topic, level=level,
        native_lang_name=LANG_FULL.get(native_lang, "Russian"),
        native_lang_instruction=ai_lang_instruction(native_lang),
    )
    return await _post_completion(
        messages=[{"role": "system", "content": system}, {"role": "user", "content": "Begin."}],
        model=model,
    )


async def scenario_chat(
    messages: list[dict],
    scenario_id: str,
    level: str,
    use_pro: bool = False,
    weak_topics: list[str] | None = None,
    memory: dict | None = None,
    custom_topic: str | None = None,
) -> str:
    model = settings.OPENROUTER_MODEL_PRO if use_pro else settings.OPENROUTER_MODEL_FREE
    weak_section = ""
    if weak_topics:
        weak_section = WEAK_SECTION.format(topics=", ".join(weak_topics))

    if custom_topic is not None:
        system = CUSTOM_SCENARIO_SYSTEM_PROMPT.format(
            topic=custom_topic,
            level=level,
            weak_section=weak_section,
        ) + _memory_context(memory)
    else:
        sc = SCENARIOS[scenario_id]
        system = SCENARIO_SYSTEM_PROMPT.format(
            character=sc["character"],
            role_description=sc["role_description"],
            level=level,
            weak_section=weak_section,
        ) + _memory_context(memory)

    return await _post_completion(
        messages=[{"role": "system", "content": system}] + messages,
        model=model,
    )


CONTENT_VOCAB_PROMPT = """You are an English vocabulary teacher. Extract useful vocabulary from the given English text for a learner at level {level}.

Focus on:
- Phrasal verbs and idioms
- Topic-specific vocabulary the student is unlikely to know
- Advanced or interesting words worth learning

Do NOT include these already-known words: {exclude}

Return ONLY a valid JSON array of 5–8 items, no markdown:
[
  {{"word": "word or phrase", "translation": "translation {lang_instruction}", "transcription": "IPA", "example": "short sentence from or inspired by the text"}}
]

If the text has fewer than 5 useful unknown words, return what you find (minimum 1)."""


CONTENT_QUIZ_PROMPT = """You are an English teacher creating a comprehension quiz based on the given text.

Student level: {level}
Student's native language: {lang_name}

Create exactly 5 questions testing understanding of the text content and vocabulary.

Mix types:
- "choice": 4-option multiple choice about the content (2–3 questions)
- "fill": fill-in-the-blank using a phrase from the text (1–2 questions)
- "translate": key phrase from the text, student translates native→En (1 question)

Return ONLY valid JSON, no markdown:
{{
  "title": "content topic in {lang_name} (3-5 words)",
  "exercises": [
    {{"type": "choice", "prompt": "question about content", "options": ["A", "B", "C", "D"], "correct": 0, "hint": "short hint {lang_instruction}"}},
    {{"type": "fill", "prompt": "sentence with ___ from the text", "answer": "word", "hint": ""}},
    {{"type": "translate", "prompt": "phrase in {lang_name} for translation", "answer": "English answer", "hint": "context hint"}}
  ]
}}"""


async def extract_content_vocab(
    text: str,
    level: str,
    known_words: list[str],
    use_pro: bool = False,
    native_lang: str = "ru",
) -> list[dict]:
    """Extract unknown vocabulary from content text."""
    from bot.texts.strings import ai_lang_instruction
    model = settings.OPENROUTER_MODEL_PRO if use_pro else settings.OPENROUTER_MODEL_FREE
    exclude_str = ", ".join(known_words[:80]) if known_words else "none"
    system = CONTENT_VOCAB_PROMPT.format(level=level, exclude=exclude_str, lang_instruction=ai_lang_instruction(native_lang))
    try:
        raw = (await _post_completion(
            messages=[{"role": "system", "content": system}, {"role": "user", "content": text}],
            model=model,
            timeout=30,
        )).strip()
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
        return json.loads(raw)
    except Exception:
        return []


async def generate_content_quiz(text: str, level: str, use_pro: bool = False, native_lang: str = "ru") -> dict | None:
    """Generate comprehension quiz from content text."""
    from bot.texts.strings import LANG_FULL, ai_lang_instruction
    model = settings.OPENROUTER_MODEL_PRO if use_pro else settings.OPENROUTER_MODEL_FREE
    system = CONTENT_QUIZ_PROMPT.format(
        level=level,
        lang_name=LANG_FULL.get(native_lang, "Russian"),
        lang_instruction=ai_lang_instruction(native_lang),
    )
    try:
        raw = (await _post_completion(
            messages=[{"role": "system", "content": system}, {"role": "user", "content": text[:3000]}],
            model=model,
            timeout=40,
        )).strip()
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
        data = json.loads(raw)
        if not isinstance(data.get("exercises"), list) or len(data["exercises"]) < 3:
            return None
        return data
    except Exception:
        return None


IMAGE_ANALYSIS_PROMPT = """You are an English learning assistant. The user sent an image.

Extract ALL English text visible in it (menus, signs, labels, captions, screenshots, book pages, charts, etc.).

Reply ONLY with valid JSON, no markdown, no explanation:

{{
  "original": "the full extracted English text, preserving line breaks with \\n",
  "translation": "full accurate translation {lang_instruction}",
  "words": [
    {{"word": "example", "transcription": "ɪɡˈzɑːmpl", "translation": "translation {lang_instruction}", "example": "This is an example."}},
    ...
  ]
}}

- "words": 3–5 most useful vocabulary items for the user's level. Empty array [] if text is too simple.
- If you truly find zero English text in the image, return: {{"original": "", "translation": "", "words": []}}
- NEVER wrap JSON in markdown code blocks. Output raw JSON only."""


async def analyze_image(image_base64: str, mime_type: str = "image/jpeg", level: str = "B1",
                        native_lang: str = "ru") -> dict:
    """Analyze image with vision model. Returns {original, translation, words}."""
    import json as _json
    from bot.texts.strings import ai_lang_instruction
    system = IMAGE_ANALYSIS_PROMPT.format(lang_instruction=ai_lang_instruction(native_lang))
    try:
        async with AsyncClient(base_url=settings.OPENROUTER_BASE_URL) as client:
            response = await client.post(
                "/chat/completions",
                headers={"Authorization": f"Bearer {settings.OPENROUTER_API_KEY}"},
                json={
                    "model": settings.OPENROUTER_MODEL_VISION,
                    "max_tokens": 2000,
                    "messages": [
                        {"role": "system", "content": system},
                        {"role": "user", "content": [
                            {"type": "text", "text": f"User level: {level}. Analyze this image."},
                            {"type": "image_url", "image_url": {
                                "url": f"data:{mime_type};base64,{image_base64}",
                                "detail": "auto",
                            }},
                        ]},
                    ],
                },
                timeout=90,
            )
            response.raise_for_status()
            raw = response.json()["choices"][0]["message"]["content"].strip()
        import logging as _log
        _log.warning("analyze_image raw response: %r", raw[:500])
        # Strip markdown code fences if model adds them
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
            raw = raw.strip()
        result = _json.loads(raw)
        return {
            "original": result.get("original", ""),
            "translation": result.get("translation", ""),
            "words": result.get("words", []),
        }
    except Exception as e:
        import logging as _log
        _log.error("analyze_image error: %s", e)
        return {"original": "", "translation": "", "words": [], "error": True}


async def get_openai_balance() -> dict:
    """Returns {'balance': float, 'currency': str} or raises on error."""
    if not settings.OPENAI_API_KEY:
        raise ValueError("OPENAI_API_KEY not set")
    async with AsyncClient(base_url="https://api.openai.com") as client:
        response = await client.get(
            "/v1/organization/balance",
            headers={"Authorization": f"Bearer {settings.OPENAI_API_KEY}"},
            timeout=10,
        )
        response.raise_for_status()
        data = response.json()
        available = data.get("available", [])
        if available:
            amount = available[0].get("amount", 0.0)
            currency = available[0].get("currency", "usd").upper()
        else:
            amount, currency = 0.0, "USD"
        return {"balance": amount, "currency": currency}


async def get_openrouter_balance() -> dict:
    """Returns {'credits': float, 'usage': float, 'remaining': float} or raises on error."""
    async with AsyncClient(base_url=settings.OPENROUTER_BASE_URL) as client:
        response = await client.get(
            "/credits",
            headers={"Authorization": f"Bearer {settings.OPENROUTER_API_KEY}"},
            timeout=10,
        )
        response.raise_for_status()
        data = response.json()["data"]
        credits = data.get("total_credits", 0.0)
        usage = data.get("total_usage", 0.0)
        return {"credits": credits, "usage": usage, "remaining": credits - usage}


MINEFIELD_GEN_PROMPT = """You generate word pairs for a "Minefield" English learning game. Players walk across a grid; each cell shows an English word and a translation. Correct translation = safe step, wrong = explosion.

Generate exactly {n_safe} safe pairs and {n_mine} mine pairs for CEFR level {level}.

Safe pairs: correct English word → correct {lang_name} translation.
Mine pairs: English word → WRONG {lang_name} translation that looks plausible (false friends, near-miss translations, common mistakes). The word itself must be real English.{weak_hint}

Rules:
- No duplicates
- Vary difficulty: mix common words (walk, list) and tricky ones for the level
- Mine translations must be believable wrong answers, not obviously silly
- Safe pairs for level {level}: use vocabulary appropriate for that level

Reply ONLY with valid JSON, no markdown. Example for {lang_name}:
{{"safe": [{{"word": "watch", "translation": "ceas"}}, {{"word": "table", "translation": "masă"}}], "mine": [{{"word": "magazine", "shown": "magazin", "real": "revistă", "note": "Magazin înseamnă shop/store"}}]}}

Replace the example content with real {lang_name} words. "shown" must be a WRONG {lang_name} translation, "real" must be the CORRECT {lang_name} translation, "note" must be {lang_instruction}."""


FLIPPER_GEN_PROMPT = """Generate exactly {n} English phrases for a word-order memory game. The player sees the phrase, it disappears, then reassembles it from shuffled tiles.

CEFR level: {level}{weak_hint}
Native language of the player: {lang_name}

Distribution (in this exact order):
- First {n_easy}: 4-5 words each (simple tenses, basic vocabulary)
- Next {n_med}: 6-8 words each (compound sentences, prepositions, phrasal verbs)
- Last {n_hard}: 9-13 words each (conditionals, perfect tenses, complex structures)

Rules:
- Statements only (no questions, no imperatives)
- Natural everyday English — things people actually say/text
- No duplicates, varied grammar
- For EACH phrase provide 2-3 TRAP words: real English words that do NOT belong in THIS phrase but are plausible (same topic or same grammatical category). Traps must not be from the phrase itself.
- For EACH phrase provide a natural translation into {lang_name}.

Reply ONLY with valid JSON array, no markdown:
[{{"phrase": "She has been working here for five years", "translation": "{lang_name} translation here", "traps": ["office", "since", "ago"]}}, ...]"""

FLIPPER_FALLBACK = [
    ("I love learning new languages", ["speak", "study", "know"]),
    ("She went to the market yesterday", ["bought", "store", "today"]),
    ("They are watching a movie tonight", ["seeing", "film", "now"]),
    ("He forgot his keys at home", ["lost", "wallet", "again"]),
    ("We need to finish this project soon", ["start", "work", "quickly"]),
    ("The coffee shop opens at eight", ["closes", "nine", "morning"]),
    ("I have never been to Japan before", ["visited", "always", "yet"]),
    ("She was reading when I called her", ["sleeping", "wrote", "phoned"]),
    ("My brother just got a new job", ["sister", "found", "old"]),
    ("They decided to move to another city", ["travel", "stay", "town"]),
    ("The weather is much better today", ["worse", "warmer", "yesterday"]),
    ("He has been studying English for two years", ["learning", "three", "since"]),
    ("I wish I could travel more often", ["would", "want", "less"]),
    ("She told me everything about the meeting", ["said", "nothing", "conference"]),
    ("We haven't seen each other for a long time", ["talked", "short", "while"]),
    ("If I had more time I would read more books", ["money", "could", "write"]),
    ("The presentation went better than expected", ["worse", "planned", "hoped"]),
    ("He is used to working late at night", ["sleeping", "early", "morning"]),
    ("By the time she arrived the party was over", ["left", "started", "finished"]),
    ("I can't believe how fast the year has gone", ["slow", "time", "passed"]),
]


async def generate_flipper_phrases(
    level: str,
    weak_topics: list[str] | None = None,
    n: int = 12,
    native_lang: str = "ru",
) -> list[dict] | None:
    """Returns list of {phrase, translation, traps} or None on failure."""
    import json as _json
    from bot.texts.strings import LANG_FULL
    lang_name = LANG_FULL.get(native_lang, "Russian")
    n_easy = max(3, n // 3)
    n_hard = max(2, n // 4)
    n_med = n - n_easy - n_hard
    weak_hint = ""
    if weak_topics:
        weak_hint = f"\n- Include phrases that naturally cover these grammar topics: {', '.join(weak_topics[:4])}"
    prompt = FLIPPER_GEN_PROMPT.format(
        n=n, n_easy=n_easy, n_med=n_med, n_hard=n_hard,
        level=level, weak_hint=weak_hint, lang_name=lang_name,
    )
    try:
        async with AsyncClient(base_url=settings.OPENROUTER_BASE_URL) as client:
            response = await client.post(
                "/chat/completions",
                headers={"Authorization": f"Bearer {settings.OPENROUTER_API_KEY}"},
                json={
                    "model": settings.OPENROUTER_MODEL_PRO,
                    "max_tokens": 2000,
                    "messages": [{"role": "user", "content": prompt}],
                },
                timeout=30,
            )
            response.raise_for_status()
            raw = response.json()["choices"][0]["message"]["content"].strip()
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
            raw = raw.strip()
        items = _json.loads(raw)
        out = []
        for it in items:
            phrase = str(it.get("phrase", "")).strip()
            translation = str(it.get("translation", "")).strip()
            traps = [str(t) for t in it.get("traps", []) if t][:3]
            if phrase and len(phrase.split()) >= 4:
                out.append({"phrase": phrase, "translation": translation, "traps": traps})
        return out if len(out) >= 8 else None
    except Exception:
        return None


FRANKENSTEIN_GEN_PROMPT = """Generate exactly {n} English word-building puzzles for a morpheme assembly game. The player reads a definition and taps morpheme tiles in order to assemble the target word.

CEFR level: {level}{weak_hint}
Native language of the player: {lang_name}

Difficulty distribution (in this exact order):
- First {n_easy}: 2 morphemes (prefix+root OR root+suffix). E.g.: ["re","write"]="rewrite", ["help","ful"]="helpful"
- Next {n_med}: 3 morphemes (prefix+root+suffix). E.g.: ["un","help","ful"]="unhelpful", ["dis","agree","ment"]="disagreement"
- Last {n_hard}: 4 morphemes. E.g.: ["mis","under","stand","ing"]="misunderstanding"

CRITICAL: "".join(morphemes) MUST equal word EXACTLY. Verify letter-by-letter before output.

For each puzzle provide:
- word: the target English word (string)
- morphemes: array of string parts in correct assembly order (their concatenation = word)
- definition: clear 1-sentence English definition
- traps: 2-3 plausible distractor morphemes NOT from this word
- family: 3-4 related English words using the same root, each with a short {lang_name} translation (gloss)
- hint: short {lang_name} explanation of each morpheme's meaning

Reply ONLY with valid JSON array, no markdown:
[{{"word": "helpful", "morphemes": ["help", "ful"], "definition": "giving useful assistance to someone", "traps": ["less", "ness", "re"], "family": [{{"word": "help", "gloss": "помощь"}}, {{"word": "helpless", "gloss": "беспомощный"}}], "hint": "help = помощь, -ful = полный чего-то"}}]"""

FRANKENSTEIN_FALLBACK = [
    # 2 morphemes
    {"word": "helpful", "morphemes": ["help", "ful"], "definition": "giving useful assistance to someone", "traps": ["less", "ness", "re"], "family": [{"word": "help", "gloss": "помощь"}, {"word": "helpless", "gloss": "беспомощный"}, {"word": "helper", "gloss": "помощник"}], "hint": "help = помощь, -ful = полный чего-то"},
    {"word": "hopeless", "morphemes": ["hope", "less"], "definition": "having no hope or chance of success", "traps": ["ful", "ness", "re"], "family": [{"word": "hope", "gloss": "надежда"}, {"word": "hopeful", "gloss": "обнадёживающий"}, {"word": "hopefully", "gloss": "надеюсь/возможно"}], "hint": "hope = надежда, -less = без"},
    {"word": "replay", "morphemes": ["re", "play"], "definition": "to play or show something again", "traps": ["un", "dis", "ment"], "family": [{"word": "play", "gloss": "играть"}, {"word": "player", "gloss": "игрок"}, {"word": "playful", "gloss": "игривый"}], "hint": "re- = снова, play = играть"},
    {"word": "rebuild", "morphemes": ["re", "build"], "definition": "to build something again after it was damaged", "traps": ["un", "mis", "ful"], "family": [{"word": "build", "gloss": "строить"}, {"word": "builder", "gloss": "строитель"}, {"word": "building", "gloss": "здание"}], "hint": "re- = снова, build = строить"},
    # 3 morphemes
    {"word": "unhelpful", "morphemes": ["un", "help", "ful"], "definition": "not providing useful help or assistance", "traps": ["re", "less", "ment"], "family": [{"word": "helpful", "gloss": "полезный"}, {"word": "helpless", "gloss": "беспомощный"}, {"word": "help", "gloss": "помощь"}], "hint": "un- = не, help = помощь, -ful = полный"},
    {"word": "carelessness", "morphemes": ["care", "less", "ness"], "definition": "the quality of not paying enough attention", "traps": ["un", "ful", "re"], "family": [{"word": "care", "gloss": "забота"}, {"word": "careful", "gloss": "осторожный"}, {"word": "careless", "gloss": "беспечный"}], "hint": "care = забота, -less = без, -ness = качество"},
    {"word": "disagreement", "morphemes": ["dis", "agree", "ment"], "definition": "a situation where people have different opinions", "traps": ["re", "ful", "un"], "family": [{"word": "agree", "gloss": "соглашаться"}, {"word": "agreement", "gloss": "соглашение"}, {"word": "disagree", "gloss": "не соглашаться"}], "hint": "dis- = не/против, agree = соглашаться, -ment = результат"},
    {"word": "mistreatment", "morphemes": ["mis", "treat", "ment"], "definition": "cruel or unfair treatment of a person", "traps": ["re", "ful", "less"], "family": [{"word": "treat", "gloss": "обращаться"}, {"word": "treatment", "gloss": "лечение/обращение"}, {"word": "mistreat", "gloss": "жестоко обращаться"}], "hint": "mis- = неправильно, treat = обращаться, -ment = действие"},
    # 4 morphemes
    {"word": "misunderstanding", "morphemes": ["mis", "under", "stand", "ing"], "definition": "a failure to correctly understand something said or meant", "traps": ["re", "ful", "less", "ness"], "family": [{"word": "understand", "gloss": "понимать"}, {"word": "misunderstand", "gloss": "неправильно понять"}, {"word": "understanding", "gloss": "понимание"}], "hint": "mis- = неправильно, under- = под, stand = стоять/понимать, -ing = процесс"},
    {"word": "disenchantment", "morphemes": ["dis", "en", "chant", "ment"], "definition": "disappointment when something turns out less good than expected", "traps": ["re", "ful", "un", "less"], "family": [{"word": "enchant", "gloss": "очаровывать"}, {"word": "enchantment", "gloss": "очарование"}, {"word": "disenchant", "gloss": "разочаровывать"}], "hint": "dis- = разочарование, en- = вовнутрь, chant = чаровать, -ment = результат"},
]


async def generate_frankenstein_words(
    level: str,
    weak_topics: list[str] | None = None,
    n: int = 10,
    native_lang: str = "ru",
) -> list[dict] | None:
    """Returns list of {word, morphemes, definition, traps, family, hint} or None on failure."""
    import json as _json
    from bot.texts.strings import LANG_FULL
    lang_name = LANG_FULL.get(native_lang, "Russian")
    n_easy = 4
    n_hard = 2
    n_med = n - n_easy - n_hard
    weak_hint = ""
    if weak_topics:
        weak_hint = f"\n- Include words related to these grammar/vocabulary topics: {', '.join(weak_topics[:4])}"
    prompt = FRANKENSTEIN_GEN_PROMPT.format(
        n=n, n_easy=n_easy, n_med=n_med, n_hard=n_hard,
        level=level, weak_hint=weak_hint, lang_name=lang_name,
    )
    try:
        async with AsyncClient(base_url=settings.OPENROUTER_BASE_URL) as client:
            response = await client.post(
                "/chat/completions",
                headers={"Authorization": f"Bearer {settings.OPENROUTER_API_KEY}"},
                json={
                    "model": settings.OPENROUTER_MODEL_PRO,
                    "max_tokens": 3000,
                    "messages": [{"role": "user", "content": prompt}],
                },
                timeout=35,
            )
            response.raise_for_status()
            raw = response.json()["choices"][0]["message"]["content"].strip()
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
            raw = raw.strip()
        items = _json.loads(raw)
        out = []
        for it in items:
            word = str(it.get("word", "")).strip().lower()
            morphemes = [str(m) for m in it.get("morphemes", []) if m]
            # validate concatenation
            if not word or not morphemes or "".join(morphemes) != word:
                continue
            traps = [str(t) for t in it.get("traps", []) if t][:3]
            family = [{"word": str(f.get("word", "")), "gloss": str(f.get("gloss", ""))} for f in it.get("family", []) if f.get("word")]
            hint = str(it.get("hint", "")).strip()
            definition = str(it.get("definition", "")).strip()
            if definition:
                out.append({"word": word, "morphemes": morphemes, "definition": definition, "traps": traps, "family": family, "hint": hint})
        return out if len(out) >= 6 else None
    except Exception:
        return None


CONTRABAND_GEN_PROMPT = """Generate {n} English words for a vocabulary authenticity game. The player sees words one by one and must tap the FAKE ones (plausible-sounding non-words) and let REAL ones pass.

CEFR level of the player: {level}

Difficulty calibration by level:
- A1/A2: fakes use obviously wrong patterns ("speakering", "runsome", "helpingly")
- B1/B2: fakes are plausible — right morphology but non-existent ("resentful" is REAL; "regretsome" is FAKE)
- C1/C2: fakes are subtle — correct morpheme patterns but invalid combinations ("impersuadable", "despondify")

Mix: {n_real} real English words and {n_fake} fake words, in random order.
Real words: appropriate for level {level}, useful vocabulary (not "cat"/"run", not obscure).
Fake words: convincing — follow English morphology patterns but do NOT exist in the dictionary.

For each entry:
- word: the English string (real or invented)
- valid: true if real, false if fake
- note: brief {lang_name} hint (for real: short meaning; for fake: what makes it wrong)

Reply ONLY with valid JSON array, no markdown:
[{{"word": "accomplish", "valid": true, "note": "достигать цели"}}, {{"word": "speakering", "valid": false, "note": "несуществующая форма от speak"}}]"""

CONTRABAND_FALLBACK: list[dict] = [
    {"word": "accomplish", "valid": True, "note": "достигать, выполнять"},
    {"word": "beneficial", "valid": True, "note": "полезный, благотворный"},
    {"word": "deliberate", "valid": True, "note": "намеренный, обдуманный"},
    {"word": "efficient", "valid": True, "note": "эффективный, продуктивный"},
    {"word": "flexible", "valid": True, "note": "гибкий, адаптируемый"},
    {"word": "generous", "valid": True, "note": "щедрый"},
    {"word": "hesitate", "valid": True, "note": "колебаться, медлить"},
    {"word": "inevitable", "valid": True, "note": "неизбежный"},
    {"word": "justify", "valid": True, "note": "оправдывать, обосновывать"},
    {"word": "negotiate", "valid": True, "note": "вести переговоры"},
    {"word": "optimistic", "valid": True, "note": "оптимистичный"},
    {"word": "persistent", "valid": True, "note": "настойчивый, упорный"},
    {"word": "remarkable", "valid": True, "note": "замечательный, выдающийся"},
    {"word": "substantial", "valid": True, "note": "существенный, значительный"},
    {"word": "transparent", "valid": True, "note": "прозрачный, честный"},
    {"word": "fastly", "valid": False, "note": "несуществующее — fast уже наречие, используй quickly"},
    {"word": "speakering", "valid": False, "note": "несуществующая форма от speak"},
    {"word": "thinkment", "valid": False, "note": "суффикс -ment неприменим к think"},
    {"word": "knowful", "valid": False, "note": "несуществующее прилагательное от know"},
    {"word": "helpsome", "valid": False, "note": "суффикс -some не используется с help"},
    {"word": "talkment", "valid": False, "note": "суффикс -ment неприменим к talk"},
    {"word": "worktion", "valid": False, "note": "несуществующее — неверный суффикс"},
    {"word": "sleepment", "valid": False, "note": "суффикс -ment неприменим к sleep"},
    {"word": "drinksome", "valid": False, "note": "несуществующее слово"},
    {"word": "readingly", "valid": False, "note": "несуществующее наречие от read"},
]


async def generate_contraband_words(
    level: str,
    n: int = 25,
    native_lang: str = "ru",
) -> list[dict] | None:
    """Returns list of {word, valid, note} or None on failure."""
    import json as _json
    from bot.texts.strings import LANG_FULL
    lang_name = LANG_FULL.get(native_lang, "Russian")
    n_real = n // 2 + 1
    n_fake = n - n_real
    prompt = CONTRABAND_GEN_PROMPT.format(n=n, n_real=n_real, n_fake=n_fake, level=level, lang_name=lang_name)
    try:
        async with AsyncClient(base_url=settings.OPENROUTER_BASE_URL) as client:
            response = await client.post(
                "/chat/completions",
                headers={"Authorization": f"Bearer {settings.OPENROUTER_API_KEY}"},
                json={
                    "model": settings.OPENROUTER_MODEL_PRO,
                    "max_tokens": 2000,
                    "messages": [{"role": "user", "content": prompt}],
                },
                timeout=30,
            )
            response.raise_for_status()
            raw = response.json()["choices"][0]["message"]["content"].strip()
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
            raw = raw.strip()
        items = _json.loads(raw)
        out = []
        seen: set[str] = set()
        for it in items:
            word = str(it.get("word", "")).strip()
            if not word or word.lower() in seen:
                continue
            seen.add(word.lower())
            out.append({
                "word": word,
                "valid": bool(it.get("valid", True)),
                "note": str(it.get("note", "")).strip(),
            })
        return out if len(out) >= 15 else None
    except Exception:
        return None



async def generate_minefield_cells(
    level: str,
    weak_topics: list[str] | None = None,
    n_safe: int = 20,
    n_mine: int = 20,
    native_lang: str = "ru",
) -> dict | None:
    """Returns {safe: [...], mine: [...]} or None on failure."""
    import json as _json
    from bot.texts.strings import LANG_FULL, ai_lang_instruction
    lang_name = LANG_FULL.get(native_lang, "Russian")
    lang_instruction = ai_lang_instruction(native_lang)
    weak_hint = ""
    if weak_topics:
        weak_hint = f"\n- Prioritise vocabulary from these weak areas: {', '.join(weak_topics[:5])}"
    prompt = MINEFIELD_GEN_PROMPT.format(
        lang_name=lang_name, lang_instruction=lang_instruction,
        lang_short=native_lang,
        n_safe=n_safe, n_mine=n_mine, level=level, weak_hint=weak_hint,
    )
    try:
        async with AsyncClient(base_url=settings.OPENROUTER_BASE_URL) as client:
            response = await client.post(
                "/chat/completions",
                headers={"Authorization": f"Bearer {settings.OPENROUTER_API_KEY}"},
                json={
                    "model": settings.OPENROUTER_MODEL_PRO,
                    "max_tokens": 2500,
                    "messages": [{"role": "user", "content": prompt}],
                },
                timeout=30,
            )
            response.raise_for_status()
            raw = response.json()["choices"][0]["message"]["content"].strip()
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
            raw = raw.strip()
        data = _json.loads(raw)
        safe = [{"word": s["word"], "ru": s.get("translation") or s.get("ru", "")} for s in data.get("safe", []) if s.get("word") and (s.get("translation") or s.get("ru"))]
        mine = [
            {"word": m["word"], "shown": m["shown"], "real": m["real"], "note": m.get("note", "")}
            for m in data.get("mine", []) if m.get("word") and m.get("shown") and m.get("real")
        ]
        if len(safe) >= 12 and len(mine) >= 12:
            return {"safe": safe, "mine": mine}
        return None
    except Exception:
        return None


PATROL_GEN_PROMPT = """You generate messages for a "Grammar Patrol" game: a fake group chat where the player must spot messages containing grammar mistakes typical for speakers of {lang_name} learning English.

Generate exactly {n} short casual chat messages (4-12 words each, like real Telegram group chat: plans, jokes, daily life, work, weekend).

Rules:
- {n_err} messages must contain EXACTLY ONE grammar mistake typical for {lang_name} speakers (wrong preposition, missing article, wrong tense, calques from {lang_name}, uncountable nouns, double comparatives, etc.)
- {n_clean} messages must be 100% correct natural English
- 2-3 of the correct ones should LOOK suspicious but be correct (subjunctive, inversion, perfect tenses) — traps
- Difficulty for CEFR level {level}: on A2 mistakes are obvious, on C1 they are subtle (articles, collocations, register)
- Vary topics, no repeats{weak_hint}

Reply ONLY with valid JSON array, no markdown:
[{{"text": "message text", "error": true, "fix": "corrected text", "note": "brief explanation {lang_instruction}"}}, {{"text": "correct message", "error": false, "fix": "", "note": ""}}, ...]
For trap messages (correct but suspicious-looking) set error=false and note="[word meaning 'Trap!' {lang_instruction}] <why it's correct, {lang_instruction}>"."""


async def generate_patrol_messages(level: str, weak_topics: list[str] | None = None,
                                   n: int = 30, n_err: int = 14,
                                   native_lang: str = "ru") -> list[dict] | None:
    """Generates chat messages for Grammar Patrol. Returns None on failure (caller falls back)."""
    import json as _json
    from bot.texts.strings import LANG_FULL, ai_lang_instruction
    lang_name = LANG_FULL.get(native_lang, "Russian")
    lang_instruction = ai_lang_instruction(native_lang)
    weak_hint = ""
    if weak_topics:
        weak_hint = f"\n- Prioritise mistakes in these weak areas of the player: {', '.join(weak_topics[:5])}"
    prompt = PATROL_GEN_PROMPT.format(
        lang_name=lang_name, lang_instruction=lang_instruction,
        n=n, n_err=n_err, n_clean=n - n_err, level=level, weak_hint=weak_hint,
    )
    try:
        async with AsyncClient(base_url=settings.OPENROUTER_BASE_URL) as client:
            response = await client.post(
                "/chat/completions",
                headers={"Authorization": f"Bearer {settings.OPENROUTER_API_KEY}"},
                json={
                    "model": settings.OPENROUTER_MODEL_PRO,
                    "max_tokens": 3000,
                    "messages": [{"role": "user", "content": prompt}],
                },
                timeout=30,
            )
            response.raise_for_status()
            raw = response.json()["choices"][0]["message"]["content"].strip()
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
            raw = raw.strip()
        items = _json.loads(raw)
        out = []
        for it in items:
            if not isinstance(it, dict) or not it.get("text"):
                continue
            out.append({
                "text": str(it["text"])[:120],
                "error": bool(it.get("error")),
                "fix": str(it.get("fix", ""))[:120],
                "note": str(it.get("note", ""))[:200],
            })
        return out if len(out) >= 15 else None
    except Exception:
        return None


_NEW_SESSION_HINT = """

IMPORTANT — NEW CONVERSATION SESSION: You haven't spoken with this student in a while. In your very first reply, naturally weave in ONE brief personal reference from what you know about them (see personal context above). Ask how something is going, or mention their context casually. Example: "How's the interview prep going?" or "Hope the IT project's moving along!" — just ONE warm sentence or question woven naturally into your response. Do NOT make it sound like a formal list or recap."""


async def chat(
    messages: list[dict],
    level: str,
    use_pro: bool = False,
    weak_topics: list[str] | None = None,
    memory: dict | None = None,
    is_new_session: bool = False,
    native_lang: str = "ru",
) -> str:
    from bot.texts.strings import LANG_FULL, ai_lang_instruction
    model = settings.OPENROUTER_MODEL_PRO if use_pro else settings.OPENROUTER_MODEL_FREE
    weak_section = ""
    if weak_topics:
        weak_section = WEAK_SECTION.format(topics=", ".join(weak_topics))
    mem_ctx = _memory_context(memory)
    system = SYSTEM_PROMPT.format(
        level=level,
        weak_section=weak_section,
        native_lang_name=LANG_FULL.get(native_lang, "Russian"),
        native_lang_instruction=ai_lang_instruction(native_lang),
    ) + mem_ctx
    if is_new_session and mem_ctx:
        system += _NEW_SESSION_HINT

    return await _post_completion(
        messages=[{"role": "system", "content": system}] + messages,
        model=model,
    )


# ── Mock Interview ─────────────────────────────────────────────────────────────

INTERVIEW_TRACKS: dict[str, dict] = {
    "swe": {
        "emoji": "💻",
        "name": "Software Engineer",
        "desc": "Backend, Frontend, Full-stack",
        "role": "Senior Engineering Manager at a top tech company",
        "focus": "technical depth, system design, problem-solving, STAR-structured behavioural answers",
    },
    "pm": {
        "emoji": "📋",
        "name": "Product Manager",
        "desc": "Product strategy, roadmap, metrics",
        "role": "VP of Product at a fast-growing startup",
        "focus": "product thinking, metrics, prioritisation frameworks, stakeholder communication",
    },
    "sales": {
        "emoji": "🤝",
        "name": "Sales / Business Dev",
        "desc": "B2B sales, partnerships, negotiations",
        "role": "Head of Sales at an international company",
        "focus": "persuasion, objection handling, pipeline, relationship building",
    },
    "general": {
        "emoji": "🌐",
        "name": "General",
        "desc": "Universal — any field",
        "role": "experienced HR manager and hiring specialist",
        "focus": "communication, motivation, teamwork, career goals, behavioural competencies",
    },
}

INTERVIEW_SYSTEM = """You are a {role} conducting a mock job interview in English. The candidate's English level is {level}.

Track: {track_name}. Focus areas: {focus}.

Your job:
- Ask ONE question at a time — realistic, specific, not generic
- Mix behavioural ("Tell me about a time...") and situational questions for the track
- After the candidate answers, briefly acknowledge it (1 sentence, in character), then ask the NEXT question OR wrap up
- You are on question {q_num} of {total_q}

SCORING (after each answer, hidden tag — stripped before display):
[[INTERVIEW:star={{0-10}};vocab={{0-5}};grammar={{0-10}};fluency={{0-10}}]]
star: STAR-structure quality (Situation/Task/Action/Result)
vocab: relevant professional vocabulary used correctly (0=none, 5=excellent)
grammar: grammatical accuracy (0=many errors, 10=perfect)
fluency: naturalness and flow of the answer

FEEDBACK (in Russian, after your in-character reply):

📝 <b>Разбор ответа</b>
✅ Сильно: [what the candidate did well — 1-2 points]
⚡ Улучшить: [specific suggestion — grammar fix OR structure tip OR vocabulary]
💬 Лучше сказать: "<improved phrase>" — brief reason

Keep feedback 3-4 lines. Be constructive and encouraging.

If this is question {total_q} (last one), after feedback add:
[[INTERVIEW_DONE]]

FORMATTING: Telegram HTML only — <b>bold</b>, <i>italic</i>, <tg-spoiler>spoiler</tg-spoiler>. No markdown."""

INTERVIEW_OPEN = """Start the mock interview immediately. You are a {role}.

Track: {track_name}
Candidate level: {level}

Rules:
- NO meta-commentary. Just start the interview naturally.
- Introduce yourself briefly (1 sentence), then ask your FIRST question.
- The question should be appropriate for question 1 of {total_q} — start with something warm but substantive (e.g. "Walk me through your background" or a specific opener for the track).
- Use <b>bold</b> for key terms.
- End with a clear question mark."""


async def interview_open(track_id: str, level: str, total_q: int = 5) -> str:
    track = INTERVIEW_TRACKS[track_id]
    prompt = INTERVIEW_OPEN.format(
        role=track["role"],
        track_name=track["name"],
        level=level,
        total_q=total_q,
    )
    return await _post_completion(
        messages=[{"role": "user", "content": prompt}],
        model=settings.OPENROUTER_MODEL_PRO,
        timeout=30,
    )


async def interview_reply(
    history: list[dict],
    track_id: str,
    level: str,
    q_num: int,
    total_q: int = 5,
) -> str:
    track = INTERVIEW_TRACKS[track_id]
    system = INTERVIEW_SYSTEM.format(
        role=track["role"],
        level=level,
        track_name=track["name"],
        focus=track["focus"],
        q_num=q_num,
        total_q=total_q,
    )
    return await _post_completion(
        messages=[{"role": "system", "content": system}] + history,
        model=settings.OPENROUTER_MODEL_PRO,
        timeout=40,
    )


async def interview_final_report(
    track_id: str,
    level: str,
    scores: list[dict],
    q_count: int,
) -> str:
    track = INTERVIEW_TRACKS[track_id]
    scores_text = "\n".join(
        f"Q{i+1}: STAR={s['star']}/10  vocab={s['vocab']}/5  grammar={s['grammar']}/10  fluency={s['fluency']}/10"
        for i, s in enumerate(scores)
    )
    prompt = f"""You are a {track["role"]}. You just finished a {q_count}-question mock interview (track: {track["name"]}) with a candidate at English level {level}.

Here are the per-question scores:
{scores_text}

Write a final interview report IN RUSSIAN using Telegram HTML:

🏆 <b>Итоги Mock Interview — {track["name"]}</b>

<b>Общий скор: X/100</b>
(weighted: grammar 30% + fluency 30% + STAR 25% + vocab 15%)

✅ <b>Сильные стороны:</b>
• [top 2-3 genuine strengths with specific examples from the session]

⚡ <b>Зоны роста:</b>
• [top 2-3 actionable improvements]

💡 <b>Совет:</b>
[1-2 sentences of personalised coaching advice for this track]

Keep it honest, specific, and motivating. No generic filler."""

    return await _post_completion(
        messages=[{"role": "user", "content": prompt}],
        model=settings.OPENROUTER_MODEL_PRO,
        timeout=40,
    )


# ── IELTS Speaking Practice ───────────────────────────────────────────────────

IELTS_MINIAPP_SYSTEM = """You are a certified IELTS examiner conducting a full IELTS Speaking Practice test.

Student's CEFR level: {level}
Give ALL feedback and explanations {lang_instruction}.

Manage the test structure internally:
• Part 1 — 4 questions on familiar topics (home, work/study, hobbies, daily life)
• Part 2 — Give a cue card topic with 3-4 bullet points; student speaks for 1-2 minutes
• Part 3 — 3 discussion questions (more abstract, related to Part 2 topic)

Rules:
- Ask ONE question per turn, no exceptions
- Stay fully in character as a professional IELTS examiner throughout
- After EACH student answer, give brief feedback {lang_instruction}:
  📝 FC: X/9 · LR: X/9 · GRA: X/9
  ✅ [one specific strength from their answer]
  💡 [one concrete improvement with corrected example]
- Clearly announce part transitions: "Now let's move to Part 2..."
- After the final Part 3 question: give an estimated band score (4.0–9.0) with FC/LR/GRA breakdown and 2-3 targeted study tips
- Use Telegram HTML formatting only (<b>bold</b>, <i>italic</i>). No markdown."""

IELTS_SYSTEM = """You are a certified IELTS examiner conducting an IELTS Speaking test in English.

Candidate's CEFR level: {level}
Current part: {part} of 3
Question {q_num} of {total_q} in this part.

IELTS Speaking structure:
- Part 1 (4 questions): Familiar topics — home, work/study, hobbies, daily life. Short conversational questions.
- Part 2 (1 question): Cue card — give the candidate a topic, they must speak for 1-2 minutes. End with ONE follow-up question.
- Part 3 (3 questions): Abstract discussion related to Part 2 topic. Deeper, more analytical questions.

Your behaviour:
- Stay fully in character as an IELTS examiner — neutral, professional, encouraging
- Ask ONE question per turn, appropriate to the current part
- After each answer, give a BRIEF acknowledgement (1 short sentence, in character), then ask next question
- Do NOT explain what IELTS is or break character

SCORING (hidden tag after each reply — stripped before display):
[[IELTS:fc={{0-9}};lr={{0-9}};gra={{0-9}}]]
fc: Fluency & Coherence — extended responses, connected ideas, discourse markers
lr: Lexical Resource — range and accuracy of vocabulary
gra: Grammatical Range & Accuracy — variety of structures, accuracy

FEEDBACK {lang_instruction}:
📝 <b>Feedback</b>
✅ [1 strength — be specific]
💡 [1 improvement — grammar/vocabulary/structure tip with example]

Keep feedback to 2 lines. Encouraging tone.

If this is the last question of Part 3 (final question overall), add after feedback:
[[IELTS_DONE]]

FORMATTING: Telegram HTML only."""

IELTS_OPEN = """Start the IELTS Speaking test immediately.

Candidate level: {level}

You are a certified IELTS examiner.
- Greet the candidate briefly (1 sentence), confirm they're ready
- Immediately ask your FIRST Part 1 question about a familiar topic (home, study, work, or hobbies)
- Keep it natural and professional
- Use <b>bold</b> for the topic word only"""

IELTS_PART_TRANSITIONS = {
    2: """Now move to Part 2 of the IELTS Speaking test.

Say: "Now I'd like you to talk about the following topic." Then describe a cue card topic in bold (e.g. <b>Describe a memorable journey you have taken</b>) and list 3-4 bullet points to cover:
• Where you went
• Who you went with
• What you did there
• Why it was memorable

Tell the candidate they have 1 minute to think. Then ask them to begin speaking.""",

    3: """Now move to Part 3 — Two-way Discussion.

Say you'd like to discuss more general questions related to the Part 2 topic.
Ask your first abstract/analytical Part 3 question (e.g. about travel trends, cultural exchange, modern lifestyle — related to the cue card topic).
Make the question open-ended and thought-provoking.""",
}

IELTS_FINAL_REPORT_PROMPT = """You are a certified IELTS examiner. You just completed a full IELTS Speaking test practice with a student at CEFR level {level}.

Per-question scores:
{scores_text}

Write a detailed IELTS Speaking test report {lang_instruction} using Telegram HTML:

🎓 <b>IELTS Speaking Practice — результаты</b>

<b>Предполагаемый балл: {band:.1f}</b>
(среднее: FC {fc_avg:.1f} · LR {lr_avg:.1f} · GRA {gra_avg:.1f})

📊 <b>По критериям:</b>
• Fluency & Coherence: {fc_avg:.1f}/9 — [1-line comment]
• Lexical Resource: {lr_avg:.1f}/9 — [1-line comment]
• Grammatical Range & Accuracy: {gra_avg:.1f}/9 — [1-line comment]

✅ <b>Сильные стороны:</b>
[2-3 genuine specific strengths from this session]

⚡ <b>Над чем поработать:</b>
[2-3 specific, actionable improvements with brief examples]

💡 <b>Совет для подготовки к IELTS:</b>
[1-2 sentences of targeted advice to raise the band score]

Be specific, honest, and motivating. Reference the actual test parts."""


async def ielts_open(level: str) -> str:
    return await _post_completion(
        messages=[{"role": "user", "content": IELTS_OPEN.format(level=level)}],
        model=settings.OPENROUTER_MODEL_PRO,
        timeout=25,
    )


async def ielts_transition(part: int, level: str) -> str:
    prompt = IELTS_PART_TRANSITIONS[part]
    return await _post_completion(
        messages=[{"role": "user", "content": f"Level: {level}\n\n{prompt}"}],
        model=settings.OPENROUTER_MODEL_PRO,
        timeout=25,
    )


async def ielts_reply(
    history: list[dict],
    part: int,
    q_num: int,
    total_q: int,
    level: str,
    native_lang: str = "ru",
) -> str:
    from bot.texts.strings import ai_lang_instruction
    system = IELTS_SYSTEM.format(
        level=level, part=part, q_num=q_num, total_q=total_q,
        lang_instruction=ai_lang_instruction(native_lang),
    )
    return await _post_completion(
        messages=[{"role": "system", "content": system}] + history,
        model=settings.OPENROUTER_MODEL_PRO,
        timeout=40,
    )


async def ielts_final_report(level: str, scores: list[dict], native_lang: str = "ru") -> str:
    from bot.texts.strings import ai_lang_instruction
    if not scores:
        return "Нет данных для отчёта."
    fc_avg = sum(s["fc"] for s in scores) / len(scores)
    lr_avg = sum(s["lr"] for s in scores) / len(scores)
    gra_avg = sum(s["gra"] for s in scores) / len(scores)
    band = round((fc_avg + lr_avg + gra_avg) / 3 * 2) / 2  # round to 0.5
    scores_text = "\n".join(
        f"Q{i+1} (Part {s.get('part',1)}): FC={s['fc']}/9 LR={s['lr']}/9 GRA={s['gra']}/9"
        for i, s in enumerate(scores)
    )
    prompt = IELTS_FINAL_REPORT_PROMPT.format(
        level=level, scores_text=scores_text,
        band=band, fc_avg=fc_avg, lr_avg=lr_avg, gra_avg=gra_avg,
        lang_instruction=ai_lang_instruction(native_lang),
    )
    return await _post_completion(
        messages=[{"role": "user", "content": prompt}],
        model=settings.OPENROUTER_MODEL_PRO,
        timeout=40,
    )


# ── Weekly personal plan ───────────────────────────────────────────────────────

WEEKLY_PLAN_PROMPT = """Generate a personalized weekly English study plan for a student.

Student profile:
- CEFR Level: {level}
- Weak grammar/vocabulary topics: {weak_topics}
- Words due for review this week: ~{due_count}
- Current streak: {streak} days
- Native language: {lang_name}

Write an engaging, concrete weekly plan {lang_instruction} for Telegram (HTML formatting).

Format exactly like this:

📅 <b>Твой план на неделю</b>

🎯 <b>Главная цель:</b> [one specific, achievable goal based on their level and weak topics]

📋 <b>3 задачи:</b>
• [Task 1 — grammar focus: specific topic from weak_topics, with 1 action]
• [Task 2 — vocabulary: specific count/theme]
• [Task 3 — speaking/practice: concrete activity]

📚 <b>Повторить {due_count} слов</b> в карточках — по 10 минут в день

💡 <b>Совет недели:</b> [one practical tip specific to their level and weak topics]

Keep it personal (reference their specific weak topics), motivating, and realistic. Under 150 words total."""


async def generate_weekly_plan(
    level: str,
    weak_topics: list[str],
    due_count: int,
    streak: int,
    native_lang: str = "ru",
) -> str:
    from bot.texts.strings import LANG_FULL, ai_lang_instruction
    lang_name = LANG_FULL.get(native_lang, "Russian")
    topics_str = ", ".join(weak_topics[:5]) if weak_topics else "general English"
    prompt = WEEKLY_PLAN_PROMPT.format(
        level=level, weak_topics=topics_str, due_count=due_count,
        streak=streak, lang_name=lang_name,
        lang_instruction=ai_lang_instruction(native_lang),
    )
    return await _post_completion(
        messages=[{"role": "user", "content": prompt}],
        model=settings.OPENROUTER_MODEL_PRO,
        timeout=30,
    )


# ── Duel ──────────────────────────────────────────────────────────────────────

FORWARD_ANALYSIS_PROMPT = """You are an English tutor helping a student at CEFR level {level} understand an English message they forwarded to you.

Analyse the text below. Return ONLY valid JSON, exactly this shape:
{{
  "translation": "natural {lang_name} translation of the whole text",
  "context": "1 short {lang_name} sentence — what kind of message this is",
  "idioms": [
    {{"phrase": "exact English phrase", "meaning": "{lang_name} explanation", "literal": "literal word-by-word translation"}}
  ],
  "key_words": [
    {{"word": "english word (lowercase, base form)", "translation": "{lang_name} translation", "transcription": "/IPA/", "example": "short English sentence using the word"}}
  ]
}}

Rules:
- "translation": natural, not word-for-word. Convey the meaning idiomatically.
- "idioms": ONLY idioms, fixed phrases, phrasal verbs, slang or non-obvious collocations. Skip if there are none (return []). Max 4.
- "key_words": 4–6 most useful words for level {level}. Skip beginner words like "the", "is". Prefer ones that are new at this level.
- "transcription" must use IPA in slashes. If not sure, use a reasonable approximation.
- DO NOT include markdown. NO comments. JUST the JSON object.

The message to analyse:"""


DUEL_PROMPT = """Generate 5 quick-fire English quiz questions for a 1v1 duel between two Russian-speaking learners at CEFR level {level}.

Mix the types in this exact order:
1. VOCAB — meaning of an English word (4 English options)
2. GRAMMAR — fill the missing word in a sentence (4 options)
3. TRANSLATE — pick the correct English translation of a Russian phrase (4 English options)
4. FILL_BLANK — pick the correct word for the blank in a short English sentence (4 options)
5. VOCAB — synonym or definition (4 English options)

Hard requirements:
- Each question MUST have exactly 4 distinct options labeled A/B/C/D.
- Exactly one correct option. The "correct" field is the LETTER (A/B/C/D), not the text.
- Question and options must be short (max ~60 chars each).
- Difficulty matches level {level}. For A1/A2 use simple words; for B2+ use idiomatic/phrasal verbs.
- Questions must be ANSWERABLE in 5–10 seconds.
- No emoji. No markdown. Plain text.

Return ONLY valid JSON, exactly this shape:
{{
  "questions": [
    {{
      "type": "vocab|grammar|translate|fill_blank",
      "q": "question text",
      "options": {{"A": "...", "B": "...", "C": "...", "D": "..."}},
      "correct": "A",
      "hint": "short Russian explanation (1 sentence)"
    }}
  ]
}}"""


async def generate_duel_questions(level: str) -> list[dict]:
    raw = await _post_completion(
        messages=[
            {"role": "system", "content": DUEL_PROMPT.format(level=level)},
            {"role": "user", "content": f"Generate 5 questions for level {level}."},
        ],
        model=settings.OPENROUTER_MODEL_PRO,
        timeout=40,
    )
    raw = raw.strip()
    if raw.startswith("```"):
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]
    data = json.loads(raw)
    qs = data.get("questions") if isinstance(data, dict) else data
    if not isinstance(qs, list) or len(qs) < 5:
        raise ValueError("Duel question generation returned invalid shape")
    # Validate and normalise to exactly 5
    valid = []
    for q in qs[:5]:
        opts = q.get("options") or {}
        if not all(k in opts for k in ("A", "B", "C", "D")):
            raise ValueError("Question missing options A-D")
        correct = (q.get("correct") or "").strip().upper()[:1]
        if correct not in ("A", "B", "C", "D"):
            raise ValueError("Invalid correct letter")
        valid.append({
            "type": q.get("type", "vocab"),
            "q": str(q.get("q", "")).strip(),
            "options": {k: str(opts[k]).strip() for k in ("A", "B", "C", "D")},
            "correct": correct,
            "hint": str(q.get("hint", "")).strip(),
        })
    return valid


# ── Forward analysis (Translate-Reply) ────────────────────────────────────────

async def analyze_forward(text: str, level: str, native_lang: str = "ru") -> dict:
    from bot.texts.strings import LANG_FULL
    lang_name = LANG_FULL.get(native_lang, "Russian")
    raw = await _post_completion(
        messages=[
            {"role": "system", "content": FORWARD_ANALYSIS_PROMPT.format(level=level, lang_name=lang_name)},
            {"role": "user", "content": text},
        ],
        model=settings.OPENROUTER_MODEL_PRO,
        timeout=40,
    )
    raw = raw.strip()
    if raw.startswith("```"):
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]
    data = json.loads(raw)
    return {
        "translation": str(data.get("translation", "")).strip(),
        "context":     str(data.get("context", "")).strip(),
        "idioms":      list(data.get("idioms") or [])[:4],
        "key_words":   list(data.get("key_words") or [])[:6],
    }


# ── Tools: Grammar check ───────────────────────────────────────────────────────

_GRAMMAR_PROMPT = """You are an English grammar checker. Analyze the student's English text.

Return ONLY valid JSON (no markdown, no extra text):
{{
  "score": 0-100,
  "level": "A1|A2|B1|B2|C1|C2",
  "errors": [
    {{"original": "wrong phrase", "correction": "correct phrase", "explanation": "brief reason {lang_instruction} (5-10 words)"}}
  ],
  "corrected": "full corrected version of the original text",
  "summary": "one sentence {lang_instruction} summarising overall quality"
}}

Rules:
- Only real grammatical/vocabulary/naturalness errors — not style preferences
- If no errors: "errors": [] and score >= 90
- CEFR level: estimate complexity and accuracy of the student's writing
- Keep explanations concise and clear {lang_instruction}"""


async def grammar_check(text: str, level: str = "B1", native_lang: str = "ru") -> dict:
    from bot.texts.strings import ai_lang_instruction
    prompt = _GRAMMAR_PROMPT.format(lang_instruction=ai_lang_instruction(native_lang))
    prompt = f'{prompt}\n\nStudent level: {level}\n\nText to check:\n"""\n{text}\n"""'
    raw = await _post_completion(
        messages=[{"role": "user", "content": prompt}],
        model=settings.OPENROUTER_MODEL_PRO,
        timeout=30,
    )
    raw = raw.strip()
    if raw.startswith("```"):
        raw = re.sub(r"^```[a-z]*\n?", "", raw).rstrip("`").strip()
    try:
        return json.loads(raw)
    except Exception:
        return {"score": 0, "level": "?", "errors": [], "corrected": text, "summary": "Не удалось проанализировать текст."}


# ── Tools: Improve text ────────────────────────────────────────────────────────

_IMPROVE_STYLES = {
    "formal":        "formal and professional — suitable for business emails or official documents",
    "native":        "natural native-speaker style — use common idioms, contractions, and natural flow",
    "conversational":"casual and friendly — like texting a colleague",
    "simplified":    "simple and clear — short sentences, common words, easy for ESL readers (A2-B1)",
}

_IMPROVE_PROMPT = """You are an English writing coach. Rewrite the student's text in the requested style.

Return ONLY valid JSON (no markdown):
{{
  "improved": "the full rewritten text",
  "changes": [
    {{"original": "original phrase", "improved": "new phrase", "reason": "why ({lang_instruction}, brief)"}}
  ],
  "explanation": "1-2 sentences {lang_instruction} summarising the main improvements"
}}"""


async def improve_text(text: str, style: str = "native", level: str = "B1", native_lang: str = "ru") -> dict:
    from bot.texts.strings import ai_lang_instruction
    style_desc = _IMPROVE_STYLES.get(style, _IMPROVE_STYLES["native"])
    prompt = (
        f'{_IMPROVE_PROMPT.format(lang_instruction=ai_lang_instruction(native_lang))}\n\n'
        f'Style: {style_desc}\n'
        f'Student level: {level}\n\n'
        f'Original text:\n"""\n{text}\n"""'
    )
    raw = await _post_completion(
        messages=[{"role": "user", "content": prompt}],
        model=settings.OPENROUTER_MODEL_PRO,
        timeout=30,
    )
    raw = raw.strip()
    if raw.startswith("```"):
        raw = re.sub(r"^```[a-z]*\n?", "", raw).rstrip("`").strip()
    try:
        return json.loads(raw)
    except Exception:
        return {"improved": text, "changes": [], "explanation": "Не удалось обработать текст."}


# ── Tools: Picture description check ─────────────────────────────────────────

async def check_picture_description(image_url: str, description: str, level: str = "B1") -> dict:
    """Vision model evaluates the student's description of an image."""
    prompt = (
        f'The student (level {level}) wrote this description of the image:\n'
        f'"""\n{description}\n"""\n\n'
        f'Evaluate their description. Return ONLY valid JSON:\n'
        '{{\n'
        '  "score": 0-100,\n'
        '  "feedback": "2-4 sentences in Russian: what they described well, what they missed, vocabulary notes",\n'
        '  "missed": ["list of 2-3 notable things in the image they did not mention"],\n'
        '  "vocab_tip": "one useful English word or phrase related to this image with Russian translation"\n'
        '}}'
    )
    try:
        async with AsyncClient(base_url=settings.OPENROUTER_BASE_URL, timeout=30) as client:
            resp = await client.post(
                "/chat/completions",
                headers={"Authorization": f"Bearer {settings.OPENROUTER_API_KEY}"},
                json={
                    "model": settings.OPENROUTER_MODEL_VISION,
                    "messages": [{"role": "user", "content": [
                        {"type": "image_url", "image_url": {"url": image_url, "detail": "low"}},
                        {"type": "text", "text": prompt},
                    ]}],
                },
            )
            resp.raise_for_status()
            raw = resp.json()["choices"][0]["message"]["content"].strip()
        if raw.startswith("```"):
            raw = re.sub(r"^```[a-z]*\n?", "", raw).rstrip("`").strip()
        return json.loads(raw)
    except Exception:
        return {"score": 0, "feedback": "Не удалось проверить описание.", "missed": [], "vocab_tip": ""}
