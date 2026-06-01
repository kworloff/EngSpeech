from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from db.models import Word

WORDS_PER_PAGE = 6

COLLECTIONS: dict[str, dict] = {
    "it": {
        "name": "💻 IT и разработка",
        "words": [
            {"word": "deploy", "translation": "развёртывать", "transcription": "dɪˈplɔɪ", "example": "We'll deploy the new version tonight."},
            {"word": "repository", "translation": "репозиторий", "transcription": "rɪˈpɒzɪtəri", "example": "Push your changes to the repository."},
            {"word": "refactor", "translation": "рефакторить", "transcription": "ˌriːˈfæktə", "example": "Let's refactor this function to make it cleaner."},
            {"word": "bandwidth", "translation": "пропускная способность", "transcription": "ˈbændwɪdθ", "example": "We don't have the bandwidth to take on new projects."},
            {"word": "scalable", "translation": "масштабируемый", "transcription": "ˈskeɪləbl", "example": "The architecture needs to be scalable from day one."},
            {"word": "legacy code", "translation": "устаревший код", "transcription": "ˈleɡəsi kəʊd", "example": "Nobody wants to maintain the legacy code."},
            {"word": "agile", "translation": "гибкая методология", "transcription": "ˈædʒaɪl", "example": "We work in agile sprints of two weeks."},
            {"word": "bottleneck", "translation": "узкое место", "transcription": "ˈbɒtlnek", "example": "The database query is the bottleneck in this flow."},
            {"word": "iterate", "translation": "итерировать", "transcription": "ˈɪtəreɪt", "example": "We iterate quickly and release often."},
            {"word": "stack", "translation": "стек технологий", "transcription": "stæk", "example": "Our stack is Python, React, and PostgreSQL."},
        ],
    },
    "travel": {
        "name": "✈️ Путешествия",
        "words": [
            {"word": "boarding pass", "translation": "посадочный талон", "transcription": "ˈbɔːdɪŋ pɑːs", "example": "Please have your boarding pass ready."},
            {"word": "layover", "translation": "пересадка", "transcription": "ˈleɪəʊvə", "example": "We have a three-hour layover in Dubai."},
            {"word": "check in", "translation": "регистрироваться / заселяться", "transcription": "tʃek ɪn", "example": "You can check in online 24 hours before your flight."},
            {"word": "currency exchange", "translation": "обмен валюты", "transcription": "ˈkʌrənsi ɪksˈtʃeɪndʒ", "example": "Where's the nearest currency exchange?"},
            {"word": "itinerary", "translation": "маршрут / план поездки", "transcription": "aɪˈtɪnərəri", "example": "Send me your itinerary so I know when to pick you up."},
            {"word": "customs", "translation": "таможня", "transcription": "ˈkʌstəmz", "example": "You must declare items over $1000 at customs."},
            {"word": "jet lag", "translation": "джетлаг", "transcription": "ˈdʒet læɡ", "example": "I'm suffering from jet lag after the 12-hour flight."},
            {"word": "round trip", "translation": "билет туда и обратно", "transcription": "raʊnd trɪp", "example": "A round trip to London costs about 300 euros."},
            {"word": "carry-on", "translation": "ручная кладь", "transcription": "ˈkæri ɒn", "example": "This bag fits as a carry-on in the overhead bin."},
            {"word": "hostel", "translation": "хостел", "transcription": "ˈhɒstəl", "example": "We stayed in a cheap hostel near the train station."},
        ],
    },
    "business": {
        "name": "💼 Бизнес и переговоры",
        "words": [
            {"word": "stakeholder", "translation": "заинтересованная сторона", "transcription": "ˈsteɪkhəʊldə", "example": "All stakeholders need to approve the budget."},
            {"word": "follow up", "translation": "уточнить / продолжить", "transcription": "ˈfɒləʊ ʌp", "example": "I'll follow up with you after the meeting."},
            {"word": "pitch", "translation": "презентация / предложение", "transcription": "pɪtʃ", "example": "She gave an impressive pitch to the investors."},
            {"word": "revenue", "translation": "выручка", "transcription": "ˈrevənjuː", "example": "Our revenue grew by 40% last quarter."},
            {"word": "leverage", "translation": "использовать преимущество", "transcription": "ˈliːvərɪdʒ", "example": "We can leverage our existing client base."},
            {"word": "deadline", "translation": "дедлайн / срок", "transcription": "ˈdedlaɪn", "example": "The deadline is Friday at 5pm."},
            {"word": "deliverable", "translation": "результат работы", "transcription": "dɪˈlɪvərəbl", "example": "The main deliverable is a working prototype."},
            {"word": "onboard", "translation": "вводить в курс дела", "transcription": "ˈɒnbɔːd", "example": "We need two weeks to onboard new hires."},
            {"word": "benchmark", "translation": "эталон / точка отсчёта", "transcription": "ˈbentʃmɑːk", "example": "Let's benchmark our performance against competitors."},
            {"word": "scalability", "translation": "масштабируемость", "transcription": "ˌskeɪləˈbɪlɪti", "example": "Investors always ask about scalability."},
        ],
    },
    "slang": {
        "name": "😎 Сленг и разговорный",
        "words": [
            {"word": "no cap", "translation": "без шуток / серьёзно", "transcription": "nəʊ kæp", "example": "This is the best pizza I've ever had, no cap."},
            {"word": "lowkey", "translation": "втихую / немного", "transcription": "ˈləʊkiː", "example": "I'm lowkey obsessed with this show."},
            {"word": "vibe", "translation": "атмосфера / чувствовать настроение", "transcription": "vaɪb", "example": "This café has such a good vibe."},
            {"word": "ghosting", "translation": "игнорировать / пропадать", "transcription": "ˈɡəʊstɪŋ", "example": "He just started ghosting me after our date."},
            {"word": "slay", "translation": "выглядеть шикарно / делать круто", "transcription": "sleɪ", "example": "You absolutely slayed that presentation."},
            {"word": "tea", "translation": "сплетни / правда", "transcription": "tiː", "example": "Spill the tea — what happened at the party?"},
            {"word": "hit different", "translation": "ощущается иначе / особенно", "transcription": "hɪt ˈdɪfrənt", "example": "Coffee hits different when you're tired."},
            {"word": "bet", "translation": "договорились / окей", "transcription": "bet", "example": "Meet you at 8? — Bet."},
            {"word": "GOAT", "translation": "лучший из лучших", "transcription": "ɡəʊt", "example": "Michael Jordan is the GOAT of basketball."},
            {"word": "rizz", "translation": "харизма / умение флиртовать", "transcription": "rɪz", "example": "He's got serious rizz — everyone loves him."},
        ],
    },
}


async def save_words(session: AsyncSession, user_id: int, words: list[dict]) -> int:
    saved = 0
    for w in words:
        word_lower = w.get("word", "").strip().lower()
        if not word_lower:
            continue
        existing = await session.execute(
            select(Word).where(Word.user_id == user_id, Word.word == word_lower)
        )
        if existing.scalar_one_or_none():
            continue
        session.add(Word(
            user_id=user_id,
            word=word_lower,
            translation=w.get("translation", ""),
            transcription=w.get("transcription") or None,
            examples=[w["example"]] if w.get("example") else [],
        ))
        saved += 1
    if saved:
        await session.commit()
    return saved


async def get_word_count(session: AsyncSession, user_id: int) -> int:
    result = await session.execute(
        select(func.count(Word.id)).where(Word.user_id == user_id)
    )
    return result.scalar() or 0


async def get_due_count(session: AsyncSession, user_id: int) -> int:
    now = datetime.now(timezone.utc)
    result = await session.execute(
        select(func.count(Word.id)).where(Word.user_id == user_id, Word.next_review <= now)
    )
    return result.scalar() or 0


async def get_due_word_ids(session: AsyncSession, user_id: int) -> list[int]:
    now = datetime.now(timezone.utc)
    result = await session.execute(
        select(Word.id)
        .where(Word.user_id == user_id, Word.next_review <= now)
        .order_by(Word.next_review)
    )
    return [row[0] for row in result.all()]


async def get_words_page(session: AsyncSession, user_id: int, page: int) -> tuple[list[Word], int]:
    total = (await session.execute(
        select(func.count(Word.id)).where(Word.user_id == user_id)
    )).scalar() or 0
    words = (await session.execute(
        select(Word)
        .where(Word.user_id == user_id)
        .order_by(Word.created_at.desc())
        .offset(page * WORDS_PER_PAGE)
        .limit(WORDS_PER_PAGE)
    )).scalars().all()
    return list(words), total


async def get_word(session: AsyncSession, word_id: int, user_id: int) -> Word | None:
    result = await session.execute(
        select(Word).where(Word.id == word_id, Word.user_id == user_id)
    )
    return result.scalar_one_or_none()


async def get_all_words(session: AsyncSession, user_id: int) -> list[Word]:
    result = await session.execute(
        select(Word).where(Word.user_id == user_id).order_by(Word.created_at.desc())
    )
    return list(result.scalars().all())


async def delete_word(session: AsyncSession, word_id: int, user_id: int) -> bool:
    word = await get_word(session, word_id, user_id)
    if not word:
        return False
    await session.delete(word)
    await session.commit()
    return True


def sm2_update(word: Word, knew: bool) -> None:
    quality = 5 if knew else 1
    if quality < 3:
        word.repetitions = 0
        word.interval = 1
    else:
        if word.repetitions == 0:
            word.interval = 1
        elif word.repetitions == 1:
            word.interval = 6
        else:
            word.interval = round(word.interval * word.ease_factor)
        word.repetitions += 1
    word.ease_factor = max(1.3, word.ease_factor + 0.1 - (5 - quality) * (0.08 + (5 - quality) * 0.02))
    word.next_review = datetime.now(timezone.utc) + timedelta(days=word.interval)
