import re

from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message
from sqlalchemy.ext.asyncio import AsyncSession

from db.models import SubscriptionPlan, User
from services.ai_service import ielts_final_report, ielts_open, ielts_reply, ielts_transition
from services.xp_service import award_custom_xp

router = Router()

# Part structure: Part1=4q, Part2=1q, Part3=3q
PART_QUESTIONS = {1: 4, 2: 1, 3: 3}
IELTS_COST = 20   # tokens for non-pro users (same as interview)

_SCORES_RE = re.compile(r"\[\[IELTS:fc=(\d+);lr=(\d+);gra=(\d+)\]\]")
_DONE_TAG = "[[IELTS_DONE]]"


def _parse_scores(text: str) -> dict | None:
    m = _SCORES_RE.search(text)
    if not m:
        return None
    return {"fc": int(m.group(1)), "lr": int(m.group(2)), "gra": int(m.group(3))}


def _strip_tags(text: str) -> str:
    return _SCORES_RE.sub("", text).replace(_DONE_TAG, "").strip()


def _is_done(text: str) -> bool:
    return _DONE_TAG in text


def _stop_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🛑 Завершить и получить отчёт", callback_data="ielts:stop")],
    ])


class IeltsState(StatesGroup):
    active = State()


@router.callback_query(F.data == "ielts:open")
async def cb_ielts_open(call: CallbackQuery, user: User, session: AsyncSession, state: FSMContext) -> None:
    await call.answer()
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except TelegramBadRequest:
        pass

    is_paid = user.subscription in (SubscriptionPlan.PRO, SubscriptionPlan.PREMIUM)
    cost_line = "" if is_paid else f"\n\n🪙 Стоимость: <b>{IELTS_COST} токенов</b> (у тебя: {user.tokens})"

    await call.message.answer(
        "🎓 <b>IELTS Speaking Practice</b>\n\n"
        "Я буду играть роль сертифицированного экзаменатора IELTS. Ты пройдёшь все 3 части Speaking теста:\n\n"
        "<b>Part 1</b> — знакомые темы (дом, работа, хобби)\n"
        "<b>Part 2</b> — монолог по карточке (1–2 минуты)\n"
        "<b>Part 3</b> — абстрактная дискуссия\n\n"
        "После каждого ответа — разбор. В конце — оценка по критериям IELTS (FC / LR / GRA) и примерный балл (4.0–9.0)."
        + cost_line,
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="▶️ Начать тест", callback_data="ielts:start", style="primary")],
            [InlineKeyboardButton(text="← Назад", callback_data="ielts:back")],
        ]),
    )


@router.callback_query(F.data == "ielts:back")
async def cb_ielts_back(call: CallbackQuery) -> None:
    try:
        await call.message.delete()
    except TelegramBadRequest:
        pass
    await call.answer()


@router.callback_query(F.data == "ielts:start")
async def cb_ielts_start(call: CallbackQuery, user: User, session: AsyncSession, state: FSMContext) -> None:
    await call.answer()

    is_paid = user.subscription in (SubscriptionPlan.PRO, SubscriptionPlan.PREMIUM)
    if not is_paid:
        if user.tokens < IELTS_COST:
            await call.message.answer(
                f"❌ Недостаточно токенов. Нужно {IELTS_COST}, у тебя {user.tokens}.\n"
                "Купи токены или подними план."
            )
            return
        user.tokens -= IELTS_COST
        await session.commit()

    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except TelegramBadRequest:
        pass

    await call.message.bot.send_chat_action(call.message.chat.id, "typing")
    opening = await ielts_open(user.level or "B1")

    await state.set_state(IeltsState.active)
    await state.update_data(
        history=[{"role": "assistant", "content": opening}],
        part=1, q_num=1, scores=[], part_q_count=0,
    )

    await call.message.answer(
        "🎓 <b>IELTS Speaking Practice — Part 1</b>\n\n" + opening,
        reply_markup=_stop_kb(),
    )


@router.message(IeltsState.active, F.text & ~F.text.startswith("/"))
async def handle_ielts_answer(message: Message, user: User, session: AsyncSession, state: FSMContext) -> None:
    data = await state.get_data()
    history: list[dict] = data.get("history", [])
    part: int = data.get("part", 1)
    q_num: int = data.get("q_num", 1)
    scores: list[dict] = data.get("scores", [])
    part_q_count: int = data.get("part_q_count", 0)

    history.append({"role": "user", "content": message.text})
    total_q = PART_QUESTIONS[part]

    await message.bot.send_chat_action(message.chat.id, "typing")
    raw = await ielts_reply(
        history, part=part, q_num=q_num, total_q=total_q,
        level=user.level or "B1", native_lang=user.native_lang or "ru",
    )

    score = _parse_scores(raw)
    if score:
        score["part"] = part
        scores.append(score)

    clean = _strip_tags(raw)
    history.append({"role": "assistant", "content": clean})

    done = _is_done(raw)
    part_q_count += 1

    # Check for part transition
    next_part = part
    next_q = q_num + 1
    next_part_q = part_q_count

    if part_q_count >= PART_QUESTIONS[part] and not done:
        next_part = part + 1
        if next_part <= 3:
            next_q = 1
            next_part_q = 0
            await state.update_data(
                history=history, part=next_part, q_num=next_q,
                scores=scores, part_q_count=next_part_q,
            )
            await message.answer(clean, reply_markup=_stop_kb())
            await message.bot.send_chat_action(message.chat.id, "typing")
            transition = await ielts_transition(next_part, user.level or "B1")
            history.append({"role": "assistant", "content": transition})
            await state.update_data(history=history)
            header = f"\n\n<b>— Part {next_part} {'Individual Long Turn' if next_part == 2 else 'Two-way Discussion'} —</b>\n\n"
            await message.answer(header + transition, reply_markup=_stop_kb())
            return

    await state.update_data(
        history=history, part=next_part, q_num=next_q,
        scores=scores, part_q_count=next_part_q,
    )

    kb = None if done else _stop_kb()
    await message.answer(clean, reply_markup=kb)

    if done:
        await _finish_ielts(message, user, session, state, scores)


@router.callback_query(F.data == "ielts:stop")
async def cb_ielts_stop(call: CallbackQuery, user: User, session: AsyncSession, state: FSMContext) -> None:
    await call.answer()
    data = await state.get_data()
    scores = data.get("scores", [])
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except TelegramBadRequest:
        pass
    await _finish_ielts(call.message, user, session, state, scores)


async def _finish_ielts(
    message: Message, user: User, session: AsyncSession,
    state: FSMContext, scores: list[dict],
) -> None:
    await state.clear()
    if not scores:
        await message.answer("Тест завершён — ответов для оценки не было.")
        return

    await message.bot.send_chat_action(message.chat.id, "typing")
    report = await ielts_final_report(
        user.level or "B1", scores, native_lang=user.native_lang or "ru"
    )

    # XP reward
    if scores:
        fc_avg = sum(s["fc"] for s in scores) / len(scores)
        band = round((fc_avg + sum(s["lr"] for s in scores) / len(scores) + sum(s["gra"] for s in scores) / len(scores)) / 3 * 2) / 2
        xp = 20 + (10 if band >= 6.0 else 0) + (10 if band >= 7.0 else 0)
        await award_custom_xp(session, user, xp)
        await session.commit()

    await message.answer(report)
