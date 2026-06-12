import random

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from api.auth import get_tg_user
from api.tracking import track
from db.models import User
from db.session import async_session_maker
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


def _generate_grid(level: int = 1) -> list[list[dict]]:
    """6×5 grid. Guaranteed safe path bottom→top.

    Mine density grows with level. Mines are a mix of:
    - false friends (magazine = магазин)
    - mismatched translations of ordinary words (blanket = подушка) — so every
      cell has to be verified, not just the famous false-friend list.
    """
    mine_p = min(0.40 + 0.06 * (level - 1), 0.72)
    mismatch_share = min(0.3 + 0.1 * (level - 1), 0.7)

    path: set[tuple[int, int]] = set()
    col = random.randrange(COLS)
    for row in range(ROWS - 1, -1, -1):
        path.add((row, col))
        for _ in range(random.randint(0, 2)):
            nc = col + random.choice([-1, 1])
            if 0 <= nc < COLS:
                col = nc
                path.add((row, col))

    ff = random.sample(FALSE_FRIENDS, len(FALSE_FRIENDS))
    tp = random.sample(TRUE_PAIRS, len(TRUE_PAIRS))
    ff_i = 0
    tp_i = 0

    def next_tp():
        nonlocal tp_i
        pair = tp[tp_i % len(tp)]
        tp_i += 1
        return pair

    grid: list[list[dict]] = []
    for r in range(ROWS):
        row_cells = []
        for c in range(COLS):
            on_path = (r, c) in path
            is_mine = (not on_path) and random.random() < mine_p
            if is_mine and random.random() < mismatch_share:
                # обманка: обычное слово с переводом от другого слова
                w, real = next_tp()
                wrong = real
                while wrong == real:
                    wrong = random.choice(TRUE_PAIRS)[1]
                row_cells.append({
                    "word": w, "shown": wrong, "safe": False,
                    "real": real, "note": f"{w} — это «{real}»",
                })
            elif is_mine and ff_i < len(ff):
                w, fake, real, note = ff[ff_i]; ff_i += 1
                row_cells.append({
                    "word": w, "shown": fake, "safe": False,
                    "real": real, "note": note,
                })
            else:
                w, ru = next_tp()
                row_cells.append({"word": w, "shown": ru, "safe": True, "real": ru, "note": ""})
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
    level = max(1, min((body.level if body else 1), 10))
    if level == 1:
        await track(user.id, "miniapp_game_minefield")
    return {"rows": ROWS, "cols": COLS, "grid": _generate_grid(level), "level": level}


# Пожизненные ачивки: (уровней пройдено, ключ, название, XP)
MILESTONES = [
    (1,  "mf_first",   "🥾 Первое поле", 10),
    (3,  "mf_sapper",  "💣 Сапёр", 25),
    (5,  "mf_veteran", "🎖 Ветеран минного поля", 50),
    (10, "mf_legend",  "👑 Легенда сапёрного дела", 100),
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
