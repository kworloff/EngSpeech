import json
import re

from httpx import AsyncClient

from core.config import settings

EXTRACT_PROMPT = """Analyze this English learning conversation and extract personal information about the student.

Return ONLY a JSON object with these fields:
- "profession": string or null (job, field of study, occupation)
- "interests": array of strings (hobbies, passions, topics they care about)
- "facts": array of strings (personal facts: city, why learning English, goals, life details)

Rules:
- Merge with current memory — keep existing values, add new ones found
- Don't invent anything not explicitly mentioned
- Max 5 items per array, max 30 chars per item
- If no new info found for a field, keep existing value

Current memory: {memory}

Conversation:
{conversation}

Reply with ONLY the JSON object, nothing else."""


async def extract_memory(messages: list[dict], current_memory: dict) -> dict:
    conversation = "\n".join(
        f"{'S' if m['role'] == 'user' else 'T'}: {m['content'][:150]}"
        for m in messages[-20:]
    )
    prompt = EXTRACT_PROMPT.format(
        memory=json.dumps(current_memory or {}, ensure_ascii=False),
        conversation=conversation,
    )
    async with AsyncClient(base_url=settings.OPENROUTER_BASE_URL) as client:
        response = await client.post(
            "/chat/completions",
            headers={"Authorization": f"Bearer {settings.OPENROUTER_API_KEY}"},
            json={
                "model": settings.OPENROUTER_MODEL_FREE,
                "messages": [{"role": "user", "content": prompt}],
            },
            timeout=20,
        )
        response.raise_for_status()

    content = response.json()["choices"][0]["message"]["content"]
    match = re.search(r"\{.*\}", content, re.DOTALL)
    if not match:
        return current_memory or {}

    try:
        new_data = json.loads(match.group())
    except json.JSONDecodeError:
        return current_memory or {}

    existing = current_memory or {}
    return {
        "profession": new_data.get("profession") or existing.get("profession"),
        "interests": list(dict.fromkeys(
            existing.get("interests", []) + (new_data.get("interests") or [])
        ))[:5],
        "facts": list(dict.fromkeys(
            existing.get("facts", []) + (new_data.get("facts") or [])
        ))[:5],
    }
