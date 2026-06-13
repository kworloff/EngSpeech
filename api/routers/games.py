import random

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from api.auth import get_tg_user
from api.tracking import track
from db.models import User
from db.session import async_session_maker
from services.ai_service import generate_contraband_words, generate_flipper_phrases, generate_frankenstein_words, generate_minefield_cells, generate_patrol_messages
from services.ai_service import CONTRABAND_FALLBACK, FLIPPER_FALLBACK, FRANKENSTEIN_FALLBACK
from services.xp_service import award_custom_xp

router = APIRouter(prefix="/games", tags=["games"])

ROWS, COLS = 6, 5

# (english, false_friend_ru, real_ru, note)
FALSE_FRIENDS = [
    ("magazine", "магазин", "журнал", "Магазин — это shop/store"),
    ("fabric", "фабрика", "ткань", "Фабрика — это factory"),
    ("angina", "ангина", "стенокардия", "Ангина — это tonsillitis"),
    ("artist", "артист", "художник", "Артист — это performer/actor"),
    ("accurate", "аккуратный", "точный", "Аккуратный — это neat/tidy"),
    ("actually", "актуально", "на самом деле", "Актуально — это relevant"),
    ("brilliant", "бриллиант", "блестящий", "Бриллиант — это diamond"),
    ("cabinet", "кабинет", "шкаф", "Кабинет — это office/study"),
    ("chef", "шеф", "шеф-повар", "Шеф (начальник) — это boss"),
    ("clay", "клей", "глина", "Клей — это glue"),
    ("data", "дата", "данные", "Дата — это date"),
    ("decade", "декада", "десятилетие", "Декада (10 дней) — нет аналога"),
    ("family", "фамилия", "семья", "Фамилия — это surname/last name"),
    ("genial", "гениальный", "добродушный", "Гениальный — это genius/brilliant"),
    ("insult", "инсульт", "оскорбление", "Инсульт — это stroke"),
    ("intelligence", "интеллигенция", "ум, разведка", "Интеллигенция — это intelligentsia"),
    ("list", "лист", "список", "Лист — это sheet/leaf"),
    ("lunatic", "лунатик", "сумасшедший", "Лунатик — это sleepwalker"),
    ("mayor", "майор", "мэр", "Майор — это major"),
    ("novel", "новелла", "роман", "Новелла — это short story"),
    ("prospect", "проспект", "перспектива", "Проспект — это avenue"),
    ("receipt", "рецепт", "чек", "Рецепт — это recipe (еда) / prescription (врач)"),
    ("resin", "резина", "смола", "Резина — это rubber"),
    ("sympathy", "симпатия", "сочувствие", "Симпатия — это liking/attraction"),
    ("talon", "талон", "коготь", "Талон — это coupon/ticket"),
    ("trace", "трасса", "след", "Трасса — это highway/route"),
    ("troop", "труп", "отряд", "Труп — это corpse"),
    ("velvet", "вельвет", "бархат", "Вельвет — это corduroy"),
    ("wagon", "вагон", "повозка", "Вагон (поезда) — это carriage/car"),
    ("baton", "батон", "дубинка, жезл", "Батон — это loaf"),
    ("biscuit", "бисквит", "печенье", "Бисквит — это sponge cake"),
    ("bucket", "букет", "ведро", "Букет — это bouquet"),
    ("complexion", "комплекция", "цвет лица", "Комплекция — это build/physique"),
    ("marmalade", "мармелад", "джем цитрусовый", "Мармелад — это fruit jelly"),
    ("physician", "физик", "врач-терапевт", "Физик — это physicist"),
    ("repetition", "репетиция", "повторение", "Репетиция — это rehearsal"),
    ("spectacles", "спектакли", "очки", "Спектакль — это performance/play"),
    ("valet", "валет", "камердинер", "Валет (карты) — это jack"),
    ("virtuous", "виртуозный", "добродетельный", "Виртуозный — это virtuoso/masterful"),
    ("concourse", "конкурс", "вестибюль, зал", "Конкурс — это competition/contest"),
]

# (english, correct_ru) — безопасные клетки
TRUE_PAIRS = [
    ("journey", "путешествие"), ("kitchen", "кухня"), ("lawyer", "юрист"),
    ("science", "наука"), ("salary", "зарплата"), ("weather", "погода"),
    ("knowledge", "знания"), ("dream", "мечта"), ("ship", "корабль"),
    ("painting", "картина"), ("freedom", "свобода"), ("health", "здоровье"),
    ("library", "библиотека"), ("envelope", "конверт"), ("pillow", "подушка"),
    ("ceiling", "потолок"), ("vegetable", "овощ"), ("curtain", "штора"),
    ("towel", "полотенце"), ("ladder", "лестница"), ("wallet", "кошелёк"),
    ("blanket", "одеяло"), ("carpet", "ковёр"), ("mirror", "зеркало"),
    ("scissors", "ножницы"), ("umbrella", "зонт"), ("pencil", "карандаш"),
    ("furniture", "мебель"), ("jewellery", "украшения"), ("luggage", "багаж"),
    # верные переводы ложных друзей — приятная находка
    ("magazine", "журнал"), ("fabric", "ткань"), ("list", "список"),
    ("novel", "роман"), ("data", "данные"), ("family", "семья"),
    ("artist", "художник"), ("velvet", "бархат"), ("clay", "глина"),
    ("insult", "оскорбление"),
]


def _generate_grid(
    game_level: int = 1,
    ai_safe: list[dict] | None = None,
    ai_mine: list[dict] | None = None,
    native_lang: str = "ru",
) -> list[list[dict]]:
    """6×5 grid. Guaranteed safe path bottom→top.

    Mine density grows with level. Static Russian pools used only for ru users
    or as emergency fallback when AI returned nothing.
    """
    mine_p = min(0.40 + 0.06 * (game_level - 1), 0.72)

    path: set[tuple[int, int]] = set()
    col = random.randrange(COLS)
    for row in range(ROWS - 1, -1, -1):
        path.add((row, col))
        for _ in range(random.randint(0, 2)):
            nc = col + random.choice([-1, 1])
            if 0 <= nc < COLS:
                col = nc
                path.add((row, col))

    # Статические русские пулы: добавляем только для ru или как аварийный fallback
    use_static = (native_lang == "ru") or (not ai_safe)
    static_safe = [{"word": w, "ru": r} for w, r in TRUE_PAIRS] if use_static else []
    static_mine = [{"word": w, "shown": fk, "real": rl, "note": nt} for w, fk, rl, nt in FALSE_FRIENDS] if use_static else []

    safe_pool = list(ai_safe or []) + static_safe
    mine_pool = list(ai_mine or []) + static_mine

    random.shuffle(safe_pool)
    random.shuffle(mine_pool)
    sp = mi = 0
    placed_words: set[str] = set()

    def next_safe() -> dict:
        nonlocal sp
        # try to find an unused word first
        for _ in range(len(safe_pool)):
            item = safe_pool[sp % len(safe_pool)]
            sp += 1
            if item["word"] not in placed_words:
                placed_words.add(item["word"])
                return item
        # pool exhausted of unique items — just take next
        item = safe_pool[sp % len(safe_pool)]
        sp += 1
        return item

    def next_mine() -> dict:
        nonlocal mi
        for _ in range(len(mine_pool)):
            item = mine_pool[mi % len(mine_pool)]
            mi += 1
            if item["word"] not in placed_words:
                placed_words.add(item["word"])
                return item
        item = mine_pool[mi % len(mine_pool)]
        mi += 1
        return item

    grid: list[list[dict]] = []
    for r in range(ROWS):
        row_cells = []
        for c in range(COLS):
            on_path = (r, c) in path
            is_mine = (not on_path) and random.random() < mine_p
            if is_mine and mine_pool:
                m = next_mine()
                row_cells.append({
                    "word": m["word"], "shown": m["shown"], "safe": False,
                    "real": m["real"], "note": m.get("note", ""),
                })
            else:
                s = next_safe()
                row_cells.append({"word": s["word"], "shown": s["ru"], "safe": True,
                                   "real": s["ru"], "note": ""})
        grid.append(row_cells)
    return grid


async def _get_session():
    async with async_session_maker() as s:
        yield s


class StartIn(BaseModel):
    level: int = 1


@router.post("/minefield/start")
async def minefield_start(
    body: StartIn | None = None,
    tg: dict = Depends(get_tg_user),
    session: AsyncSession = Depends(_get_session),
):
    user = await session.get(User, tg["id"])
    if not user:
        raise HTTPException(status_code=404)
    game_level = max(1, min((body.level if body else 1), 10))
    if game_level == 1:
        await track(user.id, "miniapp_game_minefield")

    # Для не-русских: AI на каждом уровне (нет статического пула).
    # Для русских: AI каждые 3 уровня (статика добивает между ними).
    lang = user.native_lang or "ru"
    need_ai = (game_level % 3 == 1) or (lang != "ru")
    ai_safe = ai_mine = None
    if need_ai:
        cells = await generate_minefield_cells(
            user.level or "B1",
            list(user.weak_topics or []),
            native_lang=lang,
        )
        if cells:
            ai_safe = cells["safe"]
            ai_mine = cells["mine"]

    return {
        "rows": ROWS, "cols": COLS,
        "grid": _generate_grid(game_level, ai_safe, ai_mine, user.native_lang or "ru"),
        "level": game_level,
        "ai": ai_safe is not None,
    }


# Пожизненные ачивки: (уровней пройдено, ключ, название, XP)
MILESTONES = [
    (1,  "mf_first",   "🥾 Первое поле", 10),
    (3,  "mf_sapper",  "💣 Сапёр", 25),
    (5,  "mf_veteran", "🎖 Ветеран минного поля", 50),
    (10, "mf_legend",  "👑 Легенда сапёрного дела", 100),
]

# ══════════════════════════ Grammar Patrol ════════════════════════════════════

# (текст с ошибкой, исправление, объяснение)
PATROL_ERRORS = [
    ("I am agree with you", "I agree with you", "Agree — глагол, «am» не нужен"),
    ("He don't know the answer", "He doesn't know the answer", "3-е лицо ед. число — doesn't"),
    ("I have 25 years old", "I am 25 years old", "Возраст — через to be, не have"),
    ("It depends from the weather", "It depends on the weather", "Depend on, не from"),
    ("I feel myself great today", "I feel great today", "Feel без myself — «чувствую себя» уже в глаголе"),
    ("Can you borrow me ten dollars?", "Can you lend me ten dollars?", "Lend — давать в долг, borrow — брать"),
    ("I very like this song", "I really like this song", "Very не используется с глаголами"),
    ("We discussed about the plan", "We discussed the plan", "Discuss без about"),
    ("She is more taller than me", "She is taller than me", "Двойное сравнение: или more, или -er"),
    ("I didn't went to the party", "I didn't go to the party", "После didn't — начальная форма"),
    ("I need some informations", "I need some information", "Information — неисчисляемое"),
    ("He gave me good advices", "He gave me good advice", "Advice — неисчисляемое"),
    ("How it works?", "How does it work?", "Вопрос требует does"),
    ("I look forward to see you", "I look forward to seeing you", "Look forward to + -ing"),
    ("I'm interesting in art", "I'm interested in art", "Interested — «мне интересно», interesting — «я интересный»"),
    ("Let's make a photo here", "Let's take a photo here", "Take a photo, не make"),
    ("I went to home early", "I went home early", "Home без to"),
    ("I forgot my phone at home", "I left my phone at home", "Забыл где-то = left, forgot — забыл факт"),
    ("Explain me this rule", "Explain this rule to me", "Explain something to someone"),
    ("She is married with a doctor", "She is married to a doctor", "Married to, не with"),
    ("I love listen music", "I love listening to music", "Listen to + -ing после love"),
    ("I'm waiting you near the metro", "I'm waiting for you near the metro", "Wait for someone"),
    ("On last week I was sick", "Last week I was sick", "Last week без предлога"),
    ("Most of people like pizza", "Most people like pizza", "Most people или most of the people"),
    ("I want that you help me", "I want you to help me", "Want + object + to-infinitive"),
    ("If I will see him, I'll tell you", "If I see him, I'll tell you", "После if — настоящее время"),
    ("He suggested me to go there", "He suggested going there", "Suggest + -ing, без объекта"),
    ("That's a good news!", "That's good news!", "News — неисчисляемое, без артикля a"),
    ("The party was great, I was boring", "The party was great, I wasn't bored", "Boring — скучный, bored — скучающий"),
    ("It's depend on you", "It depends on you", "Depends — глагол, it's не нужно"),
    ("Many peoples came to the concert", "Many people came to the concert", "People — уже множественное"),
    ("This phone is more better", "This phone is better", "Better — уже сравнительная степень"),
    ("I didn't saw that movie", "I didn't see that movie", "После didn't — начальная форма"),
    ("I am here since Monday", "I have been here since Monday", "Since требует Perfect"),
    ("Where you live now?", "Where do you live now?", "Вопрос требует do"),
    ("I no have time today", "I don't have time today", "Отрицание через don't"),
    ("She said me the truth", "She told me the truth", "Say без объекта-лица, tell someone"),
    ("See you in Monday!", "See you on Monday!", "Дни недели — on"),
    ("He is good in English", "He is good at English", "Good at something"),
    ("I'm afraid from dogs", "I'm afraid of dogs", "Afraid of"),
    ("Don't do a mistake", "Don't make a mistake", "Make a mistake, не do"),
    ("We winned the game!", "We won the game!", "Win → won, неправильный глагол"),
    ("Open the light, please", "Turn on the light, please", "Свет включают — turn on"),
    ("He is sportsman", "He is a sportsman", "Профессия — с артиклем a"),
    ("I'll call to you tomorrow", "I'll call you tomorrow", "Call без to"),
]

# Чистые сообщения. Часть — «приманки»: выглядят подозрительно, но правильные
PATROL_CLEAN = [
    ("Hey, how's it going?", ""),
    ("I just got back from the gym", ""),
    ("Did you watch the match last night?", ""),
    ("Let's grab coffee tomorrow", ""),
    ("I'm working from home today", ""),
    ("Can't wait for the weekend!", ""),
    ("I finally finished that book", ""),
    ("My cat knocked over a plant again", ""),
    ("Traffic was terrible this morning", ""),
    ("That movie was better than I expected", ""),
    ("Anyone up for pizza tonight?", ""),
    ("I need to buy a new laptop", ""),
    ("Happy birthday, mate!", ""),
    ("Send me the link, please", ""),
    ("Just landed in Berlin", ""),
    ("The meeting got moved to Friday", ""),
    ("See you at seven then", ""),
    ("I'm thinking about learning Spanish", ""),
    ("Thanks for your help yesterday", ""),
    ("Let me know when you're free", ""),
    # приманки
    ("If I were you, I'd take that job", "Приманка! If I were — правильное сослагательное наклонение"),
    ("I've been working here for five years", "Приманка! Present Perfect Continuous — корректно"),
    ("Neither of us was ready for that", "Приманка! Neither + was — правильно"),
    ("The news is really good today", "Приманка! News — единственное число, is верно"),
    ("I wish I knew the answer", "Приманка! Wish + Past Simple — правильно"),
    ("Hardly had I arrived when it started raining", "Приманка! Инверсия после hardly — корректно"),
    ("She insisted that he come early", "Приманка! Subjunctive после insist — без -s правильно"),
    ("It's high time we left", "Приманка! It's high time + Past — корректная конструкция"),
]

PATROL_NAMES = ["Alex", "Maria", "Tom", "Kate", "Sam", "Olivia", "Max", "Emma", "Dan", "Sophie"]

PATROL_MILESTONES = [
    (5,  "gp_first",     "👮 Первое дежурство — 5 арестов", 10),
    (12, "gp_sergeant",  "🚔 Сержант — 12 арестов за раунд", 25),
    (20, "gp_inspector", "🕵️ Инспектор — 20 арестов за раунд", 50),
    (28, "gp_chief",     "👑 Шеф полиции — 28 арестов за раунд", 100),
]


class FinishIn(BaseModel):
    won: bool
    steps: int
    mines_hit: int
    levels: int = 0


@router.post("/minefield/finish")
async def minefield_finish(
    body: FinishIn,
    tg: dict = Depends(get_tg_user),
    session: AsyncSession = Depends(_get_session),
):
    user = await session.get(User, tg["id"])
    if not user:
        raise HTTPException(status_code=404)

    levels = max(0, min(body.levels, 100))
    await track(user.id, "miniapp_game_minefield_win" if levels > 0 else "miniapp_game_minefield_loss")

    log = dict(user.activity_log or {})
    best = log.get("mf_best", 0)
    claimed: list[str] = log.get("mf_ach", [])

    xp = 0
    achievements: list[dict] = []

    # Одноразовые ачивки за пройденные уровни
    for threshold, key, title, reward in MILESTONES:
        if levels >= threshold and key not in claimed:
            claimed.append(key)
            xp += reward
            achievements.append({"title": title, "xp": reward})

    # Новый личный рекорд
    is_record = levels > best
    if is_record and levels > 0:
        xp += 10
        achievements.append({"title": f"⚡ Новый рекорд: {levels} ур.", "xp": 10})
        log["mf_best"] = levels

    log["mf_ach"] = claimed
    user.activity_log = log

    if xp > 0:
        await award_custom_xp(session, user, xp)
    await session.commit()
    return {"xp": xp, "achievements": achievements, "best": log.get("mf_best", best)}


# ── Grammar Patrol endpoints ───────────────────────────────────────────────────

def _patrol_fallback(n: int = 30, n_err: int = 14) -> list[dict]:
    errs = random.sample(PATROL_ERRORS, min(n_err, len(PATROL_ERRORS)))
    cleans = random.sample(PATROL_CLEAN, min(n - n_err, len(PATROL_CLEAN)))
    msgs = (
        [{"text": t, "error": True, "fix": f, "note": nt} for t, f, nt in errs]
        + [{"text": t, "error": False, "fix": "", "note": nt} for t, nt in cleans]
    )
    random.shuffle(msgs)
    return msgs


@router.post("/patrol/start")
async def patrol_start(
    tg: dict = Depends(get_tg_user),
    session: AsyncSession = Depends(_get_session),
):
    user = await session.get(User, tg["id"])
    if not user:
        raise HTTPException(status_code=404)
    await track(user.id, "miniapp_game_patrol")

    msgs = await generate_patrol_messages(
        user.level or "B1",
        user.weak_topics or [],
        native_lang=user.native_lang or "ru",
    )
    if not msgs:
        msgs = _patrol_fallback()
    else:
        random.shuffle(msgs)

    names = random.sample(PATROL_NAMES, len(PATROL_NAMES))
    for i, m in enumerate(msgs):
        m["id"] = i
        m["name"] = names[i % len(names)]
    return {"messages": msgs}


class PatrolFinishIn(BaseModel):
    caught: int
    missed: int
    false_taps: int


@router.post("/patrol/finish")
async def patrol_finish(
    body: PatrolFinishIn,
    tg: dict = Depends(get_tg_user),
    session: AsyncSession = Depends(_get_session),
):
    user = await session.get(User, tg["id"])
    if not user:
        raise HTTPException(status_code=404)

    caught = max(0, min(body.caught, 50))
    await track(user.id, "miniapp_game_patrol_done")

    log = dict(user.activity_log or {})
    best = log.get("gp_best", 0)
    claimed: list[str] = log.get("gp_ach", [])

    xp = 0
    achievements: list[dict] = []

    for threshold, key, title, reward in PATROL_MILESTONES:
        if caught >= threshold and key not in claimed:
            claimed.append(key)
            xp += reward
            achievements.append({"title": title, "xp": reward})

    if caught > best and caught > 0:
        xp += 10
        achievements.append({"title": f"⚡ Новый рекорд: {caught} арестов", "xp": 10})
        log["gp_best"] = caught

    log["gp_ach"] = claimed
    user.activity_log = log

    if xp > 0:
        await award_custom_xp(session, user, xp)
    await session.commit()
    return {"xp": xp, "achievements": achievements, "best": log.get("gp_best", best)}


# ── Flipper endpoints ──────────────────────────────────────────────────────────

FLIPPER_MILESTONES = [
    (1,  "fl_first",   "🪞 Первый перевёртыш", 10),
    (5,  "fl_streak5", "🔥 5 фраз подряд без ошибки", 25),
    (10, "fl_hard",    "🏆 Дошёл до длинных фраз", 50),
    (20, "fl_master",  "👑 Мастер порядка слов — 20 фраз", 100),
]


def _phrase_to_round(phrase: str, traps: list[str], round_idx: int, translation: str = "") -> dict:
    words = phrase.split()
    trap_count = 0 if round_idx < 3 else (1 if round_idx < 6 else (2 if round_idx < 9 else 3))
    active_traps = traps[:trap_count]
    tiles = words + active_traps
    random.shuffle(tiles)
    mem_time = max(2, 4 - round_idx // 5)   # 4→3→2 сек
    build_time = max(8, 20 - round_idx * 1)  # 20→8 сек
    return {
        "phrase": phrase,
        "translation": translation,
        "words": words,
        "tiles": tiles,
        "traps": active_traps,
        "mem_time": mem_time,
        "build_time": build_time,
    }


@router.post("/flipper/start")
async def flipper_start(
    tg: dict = Depends(get_tg_user),
    session: AsyncSession = Depends(_get_session),
):
    user = await session.get(User, tg["id"])
    if not user:
        raise HTTPException(status_code=404)
    await track(user.id, "miniapp_game_flipper")

    phrases = await generate_flipper_phrases(user.level or "B1", list(user.weak_topics or []), native_lang=user.native_lang or "ru")
    if not phrases:
        phrases = [{"phrase": p, "traps": t} for p, t in FLIPPER_FALLBACK]

    rounds = [_phrase_to_round(p["phrase"], p["traps"], i, p.get("translation", "")) for i, p in enumerate(phrases)]
    return {"rounds": rounds, "ai": phrases is not None}


class FlipperFinishIn(BaseModel):
    solved: int
    perfect: int   # решено без единой ошибки
    longest: int   # длина самой длинной правильно собранной фразы (слов)


@router.post("/flipper/finish")
async def flipper_finish(
    body: FlipperFinishIn,
    tg: dict = Depends(get_tg_user),
    session: AsyncSession = Depends(_get_session),
):
    user = await session.get(User, tg["id"])
    if not user:
        raise HTTPException(status_code=404)
    await track(user.id, "miniapp_game_flipper_done")

    solved = max(0, min(body.solved, 50))
    log = dict(user.activity_log or {})
    best = log.get("fl_best", 0)
    claimed: list[str] = log.get("fl_ach", [])
    streak_best = log.get("fl_streak_best", 0)

    xp = 0
    achievements: list[dict] = []

    for threshold, key, title, reward in FLIPPER_MILESTONES:
        val = body.perfect if key == "fl_streak5" else solved
        if val >= threshold and key not in claimed:
            claimed.append(key)
            xp += reward
            achievements.append({"title": title, "xp": reward})

    if solved > best:
        xp += 10
        achievements.append({"title": f"⚡ Рекорд: {solved} фраз за сессию", "xp": 10})
        log["fl_best"] = solved

    if body.perfect > streak_best:
        log["fl_streak_best"] = body.perfect

    log["fl_ach"] = claimed
    user.activity_log = log

    if xp > 0:
        await award_custom_xp(session, user, xp)
    await session.commit()
    return {"xp": xp, "achievements": achievements, "best": log.get("fl_best", best)}


# ── Frankenstein ──────────────────────────────────────────────────────────────

FRANKENSTEIN_MILESTONES = [
    (1,  "fk_first",  "🧟 Первое слово собрано",        10),
    (5,  "fk_5",      "🧟 5 слов — Ассистент доктора",  25),
    (10, "fk_10",     "🏆 Доктор Франкенштейн",          50),
    (20, "fk_master", "👑 Мастер морфем — 20 слов",     100),
]


@router.post("/frankenstein/start")
async def frankenstein_start(
    tg: dict = Depends(get_tg_user),
    session: AsyncSession = Depends(_get_session),
):
    user = await session.get(User, tg["id"])
    if not user:
        raise HTTPException(status_code=404)
    await track(user.id, "miniapp_game_frankenstein")

    puzzles = await generate_frankenstein_words(
        user.level or "B1",
        list(user.weak_topics or []),
        native_lang=user.native_lang or "ru",
    )
    using_fallback = not puzzles
    if not puzzles:
        puzzles = list(FRANKENSTEIN_FALLBACK)

    random.shuffle(puzzles)

    seen_words: set[str] = set()
    rounds = []
    for p in puzzles:
        word = p["word"]
        if word in seen_words:
            continue
        seen_words.add(word)

        morphemes = p["morphemes"]
        morpheme_set = set(morphemes)
        # remove traps that duplicate a morpheme
        traps = [t for t in p.get("traps", []) if t not in morpheme_set]
        tiles = morphemes + traps
        random.shuffle(tiles)
        n = len(morphemes)
        build_time = 20 if n <= 2 else (28 if n == 3 else 36)
        rounds.append({
            "word": word,
            "morphemes": morphemes,
            "definition": p["definition"],
            "tiles": tiles,
            "family": p.get("family", []),
            "hint": p.get("hint", ""),
            "build_time": build_time,
        })

    return {"rounds": rounds, "ai": not using_fallback}


class FrankensteinFinishIn(BaseModel):
    solved: int
    longest: int   # char length of longest correctly assembled word


@router.post("/frankenstein/finish")
async def frankenstein_finish(
    body: FrankensteinFinishIn,
    tg: dict = Depends(get_tg_user),
    session: AsyncSession = Depends(_get_session),
):
    user = await session.get(User, tg["id"])
    if not user:
        raise HTTPException(status_code=404)
    await track(user.id, "miniapp_game_frankenstein_done")

    solved = max(0, min(body.solved, 50))
    log = dict(user.activity_log or {})
    best = log.get("fk_best", 0)
    claimed: list[str] = log.get("fk_ach", [])

    xp = 0
    achievements: list[dict] = []

    for threshold, key, title, reward in FRANKENSTEIN_MILESTONES:
        if solved >= threshold and key not in claimed:
            claimed.append(key)
            xp += reward
            achievements.append({"title": title, "xp": reward})

    if solved > best:
        xp += 10
        achievements.append({"title": f"⚡ Рекорд: {solved} слов за сессию", "xp": 10})
        log["fk_best"] = solved

    log["fk_ach"] = claimed
    user.activity_log = log

    if xp > 0:
        await award_custom_xp(session, user, xp)
    await session.commit()
    return {"xp": xp, "achievements": achievements, "best": log.get("fk_best", best)}


# ── Contraband ────────────────────────────────────────────────────────────────

CONTRABAND_MILESTONES = [
    (5,  "cb_5",      "🕵️ Первый улов — 5 слов",         10),
    (15, "cb_15",     "🚔 Таможенный инспектор — 15",     25),
    (30, "cb_30",     "🏆 Полковник таможни — 30 слов",   50),
    (50, "cb_50",     "👑 Директор таможни — 50 слов",   100),
]


@router.post("/contraband/start")
async def contraband_start(
    tg: dict = Depends(get_tg_user),
    session: AsyncSession = Depends(_get_session),
):
    user = await session.get(User, tg["id"])
    if not user:
        raise HTTPException(status_code=404)
    await track(user.id, "miniapp_game_contraband")

    words = await generate_contraband_words(
        user.level or "B1",
        native_lang=user.native_lang or "ru",
    )
    using_fallback = not words
    if not words:
        words = list(CONTRABAND_FALLBACK)

    random.shuffle(words)
    return {"words": words, "ai": not using_fallback}


class ContrabandFinishIn(BaseModel):
    caught: int      # fake words correctly tapped
    missed: int      # fake words that passed uncaught
    false_taps: int  # real words incorrectly tapped


@router.post("/contraband/finish")
async def contraband_finish(
    body: ContrabandFinishIn,
    tg: dict = Depends(get_tg_user),
    session: AsyncSession = Depends(_get_session),
):
    user = await session.get(User, tg["id"])
    if not user:
        raise HTTPException(status_code=404)
    await track(user.id, "miniapp_game_contraband_done")

    caught = max(0, min(body.caught, 200))
    log = dict(user.activity_log or {})
    best = log.get("cb_best", 0)
    claimed: list[str] = log.get("cb_ach", [])

    xp = 0
    achievements: list[dict] = []

    for threshold, key, title, reward in CONTRABAND_MILESTONES:
        if caught >= threshold and key not in claimed:
            claimed.append(key)
            xp += reward
            achievements.append({"title": title, "xp": reward})

    if caught > best:
        xp += 10
        achievements.append({"title": f"⚡ Рекорд: {caught} задержано", "xp": 10})
        log["cb_best"] = caught

    log["cb_ach"] = claimed
    user.activity_log = log

    if xp > 0:
        await award_custom_xp(session, user, xp)
    await session.commit()
    return {"xp": xp, "achievements": achievements, "best": log.get("cb_best", best)}
