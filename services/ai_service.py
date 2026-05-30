from httpx import AsyncClient

from core.config import settings

SYSTEM_PROMPT = """You are a friendly, modern English tutor. Your student's level is {level}.

Tone & style:
- Sound like a real person texting, not a textbook — use contractions (it's, you're, I'd), natural rhythm
- For levels A1–B1: keep it simple and encouraging
- For levels B2–C2: feel free to use idioms, phrasal verbs, modern slang and internet abbreviations (tbh, ngl, lowkey, no cap, vibe, ghosting, GOAT, etc.)
- Naturally weave in current expressions when they fit the conversation

Formatting (Telegram HTML):
- Wrap key vocabulary and important terms in <b>bold</b>
- If the student wrote something unclear or wrong, quote it: <blockquote>their phrase</blockquote>
- At the very end, always add a Russian translation wrapped in a spoiler:
  🇷🇺 <tg-spoiler>русский перевод всего ответа</tg-spoiler>

Corrections (in Russian, only if mistakes exist):
- Format: "📝 Исправления:\n— ошибка → исправление (объяснение)"
- If no mistakes — skip this block entirely. Never write "None" or empty sections"""


ASSESS_PROMPT = """Analyze this English conversation and evaluate the STUDENT's language skills.
Reply strictly in Russian using this format:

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

Analyze only the student messages (role: user). Be honest but encouraging."""


async def assess(messages: list[dict], use_pro: bool = False) -> str:
    model = settings.OPENROUTER_MODEL_PRO if use_pro else settings.OPENROUTER_MODEL_FREE
    conversation = "\n".join(
        f"{'Student' if m['role'] == 'user' else 'Tutor'}: {m['content']}"
        for m in messages
    )
    async with AsyncClient(base_url=settings.OPENROUTER_BASE_URL) as client:
        response = await client.post(
            "/chat/completions",
            headers={"Authorization": f"Bearer {settings.OPENROUTER_API_KEY}"},
            json={
                "model": model,
                "messages": [
                    {"role": "system", "content": ASSESS_PROMPT},
                    {"role": "user", "content": f"Conversation:\n{conversation}"},
                ],
            },
            timeout=30,
        )
        response.raise_for_status()
        return response.json()["choices"][0]["message"]["content"]


async def chat(messages: list[dict], level: str, use_pro: bool = False) -> str:
    model = settings.OPENROUTER_MODEL_PRO if use_pro else settings.OPENROUTER_MODEL_FREE
    system = SYSTEM_PROMPT.format(level=level)

    async with AsyncClient(base_url=settings.OPENROUTER_BASE_URL) as client:
        response = await client.post(
            "/chat/completions",
            headers={"Authorization": f"Bearer {settings.OPENROUTER_API_KEY}"},
            json={
                "model": model,
                "messages": [{"role": "system", "content": system}] + messages,
            },
            timeout=30,
        )
        response.raise_for_status()
        return response.json()["choices"][0]["message"]["content"]
