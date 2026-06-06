from sqlalchemy.ext.asyncio import AsyncSession

from db.models import TokenTransaction, User

# Стоимость в токенах за одну операцию
TOKEN_COSTS = {
    "text":          1,   # текстовый обмен
    "voice":         6,   # голосовой обмен (STT + TTS + LLM, в ~6x дороже текста)
    "content_lesson": 15, # урок из своего контента (Pro/Premium feature)
    "tool_image":      8,  # перевод картинки (инструменты)
    "tool_grammar":    2,  # проверка грамматики
    "tool_rewrite":    3,  # рерайтер
    "tool_email":      5,  # email помощник
    "tool_level":      2,  # анализ уровня текста
    "shadowing":      15,  # сессия шэдоуинга
    "interview":      20,  # mock interview сессия (5 вопросов)
    "duel":            5,  # 1v1 дуэль — генерация 5 вопросов AI
    "forward_analyze": 1,  # разбор пересланного сообщения (Translate-Reply)
}

# Пакеты токенов: себестоимость текст-обмена ~9.5 коп, маржа 50% → ~19 коп/токен
# stars рассчитаны по курсу ~2 ₽/★ (аналогично подпискам)
TOKEN_PACKS = {
    "tokens_sm": {
        "tokens": 250,
        "stars":  25,
        "rub":    "49",
        "label":  "🪙 250 токенов",
        "description": "250 текстовых или ~40 голосовых обменов",
    },
    "tokens_md": {
        "tokens": 500,
        "stars":  50,
        "rub":    "99",
        "label":  "🪙 500 токенов",
        "description": "500 текстовых или ~80 голосовых обменов",
    },
    "tokens_lg": {
        "tokens": 1000,
        "stars":  100,
        "rub":    "199",
        "label":  "🪙 1000 токенов",
        "description": "1000 текстовых или ~165 голосовых обменов",
    },
}


async def deduct_tokens(session: AsyncSession, user: User, cost_type: str) -> bool:
    """Списывает токены. Возвращает True если успешно, False если недостаточно."""
    cost = TOKEN_COSTS.get(cost_type, 1)
    if user.tokens < cost:
        return False
    user.tokens -= cost
    session.add(TokenTransaction(
        user_id=user.id,
        amount=-cost,
        description=cost_type,
    ))
    return True


async def add_tokens(session: AsyncSession, user: User, amount: int, description: str) -> None:
    user.tokens += amount
    session.add(TokenTransaction(
        user_id=user.id,
        amount=amount,
        description=description,
    ))
