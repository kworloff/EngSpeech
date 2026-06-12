import random

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from api.auth import get_tg_user
from api.tracking import track
from db.models import User
from db.session import async_session_maker
from services.xp_service import award_xp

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


def _generate_grid() -> list[list[dict]]:
    """6×5 grid. Guaranteed safe path bottom→top. ~40% of other cells are mines."""
    # 1. Случайный безопасный путь снизу вверх
    path: set[tuple[int, int]] = set()
    col = random.randrange(COLS)
    for row in range(ROWS - 1, -1, -1):
        path.add((row, col))
        # боковое смещение внутри ряда (0–2 шага)
        for _ in range(random.randint(0, 2)):
            nc = col + random.choice([-1, 1])
            if 0 <= nc < COLS:
                col = nc
                path.add((row, col))

    ff = random.sample(FALSE_FRIENDS, min(len(FALSE_FRIENDS), ROWS * COLS))
    tp = random.sample(TRUE_PAIRS, min(len(TRUE_PAIRS), ROWS * COLS))
    ff_i = tp_i = 0

    grid: list[list[dict]] = []
    for r in range(ROWS):
        row_cells = []
        for c in range(COLS):
            on_path = (r, c) in path
            is_mine = (not on_path) and random.random() < 0.45 and ff_i < len(ff)
            if is_mine:
                w, fake, real, note = ff[ff_i]; ff_i += 1
                row_cells.append({
                    "word": w, "shown": fake, "safe": False,
                    "real": real, "note": note,
                })
            else:
                w, ru = tp[tp_i]; tp_i += 1
                row_cells.append({"word": w, "shown": ru, "safe": True, "real": ru, "note": ""})
        grid.append(row_cells)
    return grid


async def _get_session():
    async with async_session_maker() as s:
        yield s


@router.post("/minefield/start")
async def minefield_start(
    tg: dict = Depends(get_tg_user),
    session: AsyncSession = Depends(_get_session),
):
    user = await session.get(User, tg["id"])
    if not user:
        raise HTTPException(status_code=404)
    await track(user.id, "miniapp_game_minefield")
    return {"rows": ROWS, "cols": COLS, "grid": _generate_grid()}


class FinishIn(BaseModel):
    won: bool
    steps: int
    mines_hit: int


@router.post("/minefield/finish")
async def minefield_finish(
    body: FinishIn,
    tg: dict = Depends(get_tg_user),
    session: AsyncSession = Depends(_get_session),
):
    user = await session.get(User, tg["id"])
    if not user:
        raise HTTPException(status_code=404)
    action = "game_win" if body.won else "game_play"
    await track(user.id, "miniapp_game_minefield_win" if body.won else "miniapp_game_minefield_loss")
    await award_xp(session, user, action)
    await session.commit()
    return {"xp": 15 if body.won else 5}
