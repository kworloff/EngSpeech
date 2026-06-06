import asyncio
import logging
import time
from urllib.parse import quote

from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)
from sqlalchemy.ext.asyncio import AsyncSession

from bot.states.onboarding import Duel as DuelState
from core.config import settings
from db.models import Duel, SubscriptionPlan, User
from db.session import async_session_maker
from services.ai_service import generate_duel_questions
from services.duel_service import (
    DUEL_TOKEN_COST,
    MAX_ACTIVE_DUELS_PER_USER,
    attach_opponent,
    count_active_duels,
    create_duel,
    get_duel,
    get_user_stats,
    submit_answer,
    winner_id,
)
from services.token_service import deduct_tokens
from services.xp_service import award_xp

router = Router()
log = logging.getLogger(__name__)


# ── Keyboards ─────────────────────────────────────────────────────────────────

def _intro_kb(has_paid: bool, tokens: int) -> InlineKeyboardMarkup:
    txt = "⚔️ Начать дуэль" if has_paid or tokens >= DUEL_TOKEN_COST else f"⚔️ Начать дуэль ({DUEL_TOKEN_COST} токенов)"
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=txt, callback_data="duel:create")],
        [InlineKeyboardButton(text="📊 Моя статистика", callback_data="duel:stats")],
    ])


def _share_kb(duel_id: int, bot_username: str) -> InlineKeyboardMarkup:
    deep_link = f"https://t.me/{bot_username}?start=duel_{duel_id}"
    share_url = (
        f"https://t.me/share/url?url={quote(deep_link)}"
        f"&text={quote('⚔️ Вызываю тебя на дуэль по английскому! 5 вопросов, кто быстрее и точнее.')}"
    )
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📤 Поделиться вызовом", url=share_url)],
        [InlineKeyboardButton(text="❌ Отменить дуэль", callback_data=f"duel:cancel:{duel_id}")],
    ])


def _accept_kb(duel_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Принять вызов", callback_data=f"duel:accept:{duel_id}")],
        [InlineKeyboardButton(text="❌ Отклонить", callback_data=f"duel:decline:{duel_id}")],
    ])


def _question_kb(duel_id: int, q_idx: int) -> InlineKeyboardMarkup:
    rows = [
        [
            InlineKeyboardButton(text="A", callback_data=f"duel:ans:{duel_id}:{q_idx}:A"),
            InlineKeyboardButton(text="B", callback_data=f"duel:ans:{duel_id}:{q_idx}:B"),
        ],
        [
            InlineKeyboardButton(text="C", callback_data=f"duel:ans:{duel_id}:{q_idx}:C"),
            InlineKeyboardButton(text="D", callback_data=f"duel:ans:{duel_id}:{q_idx}:D"),
        ],
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)


# ── Helpers ───────────────────────────────────────────────────────────────────

def _format_question(q: dict, q_idx: int, total: int) -> str:
    type_label = {
        "vocab":      "📚 Vocab",
        "grammar":    "✏️ Grammar",
        "translate":  "🔁 Translate",
        "fill_blank": "🧩 Fill the blank",
    }.get(q.get("type", "vocab"), "📚 Vocab")
    opts = q["options"]
    return (
        f"<b>Вопрос {q_idx + 1} / {total}</b>  ·  <i>{type_label}</i>\n\n"
        f"{q['q']}\n\n"
        f"<b>A.</b> {opts['A']}\n"
        f"<b>B.</b> {opts['B']}\n"
        f"<b>C.</b> {opts['C']}\n"
        f"<b>D.</b> {opts['D']}"
    )


async def _send_question(message: Message, duel: Duel, q_idx: int, state: FSMContext) -> None:
    q = duel.questions[q_idx]
    text = _format_question(q, q_idx, len(duel.questions))
    sent = await message.answer(text, reply_markup=_question_kb(duel.id, q_idx))
    await state.update_data(
        duel_id=duel.id,
        current_q=q_idx,
        q_started_at=int(time.time() * 1000),
        msg_id=sent.message_id,
    )


def _format_result(duel: Duel, viewer_id: int) -> str:
    is_ch = viewer_id == duel.challenger_id
    my_score = duel.challenger_score if is_ch else duel.opponent_score
    op_score = duel.opponent_score if is_ch else duel.challenger_score
    my_correct = sum(1 for a in (duel.challenger_answers if is_ch else duel.opponent_answers) if a.get("correct"))
    op_correct = sum(1 for a in (duel.opponent_answers if is_ch else duel.challenger_answers) if a.get("correct"))
    total = len(duel.questions)

    win = winner_id(duel)
    if win is None:
        verdict = "🤝 <b>Ничья!</b>"
    elif win == viewer_id:
        verdict = "🏆 <b>Победа!</b>"
    else:
        verdict = "💀 <b>Поражение</b>"

    return (
        f"{verdict}\n\n"
        f"⚔️ <b>Итоги дуэли</b>\n\n"
        f"Ты:           <b>{my_score}</b>  ({my_correct}/{total} ✓)\n"
        f"Оппонент:  <b>{op_score}</b>  ({op_correct}/{total} ✓)"
    )


async def _finalize_for_user(message: Message, user: User, session: AsyncSession, duel: Duel) -> None:
    """Show result + award XP. Called when one side finishes (waits for other)."""
    if duel.status != "done":
        # Still waiting for the other player
        await message.answer(
            "⏳ <b>Ждём оппонента...</b>\n\n"
            "Ты прошёл все вопросы. Как только противник закончит — я пришлю итоги.",
        )
        return

    # Both finished — award XP, show result
    win = winner_id(duel)
    if win == user.id:
        action, xp = "duel_win", 20
    elif win is None:
        action, xp = "duel_draw", 10
    else:
        action, xp = "duel_loss", 5
    await award_xp(session, user, action)
    await session.commit()

    await message.answer(_format_result(duel, user.id) + f"\n\n⭐ +{xp} XP")


async def _notify_other_side(bot, duel: Duel, just_finished_user_id: int) -> None:
    """If both are done, ping the other side with the result."""
    if duel.status != "done":
        return
    other_id = duel.opponent_id if just_finished_user_id == duel.challenger_id else duel.challenger_id
    if not other_id:
        return
    try:
        async with async_session_maker() as session:
            other = await session.get(User, other_id)
            if not other:
                return
            win = winner_id(duel)
            if win == other.id:
                action, xp = "duel_win", 20
            elif win is None:
                action, xp = "duel_draw", 10
            else:
                action, xp = "duel_loss", 5
            await award_xp(session, other, action)
            await session.commit()
            await bot.send_message(
                other_id,
                _format_result(duel, other_id) + f"\n\n⭐ +{xp} XP",
            )
    except Exception as e:
        log.warning("notify other side failed: %s", e)


# ── Entry handler ─────────────────────────────────────────────────────────────

@router.callback_query(F.data == "duel:open")
async def cb_duel_open(call: CallbackQuery, user: User, session: AsyncSession) -> None:
    await call.answer()
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except TelegramBadRequest:
        pass

    stats = await get_user_stats(session, user.id)
    active = await count_active_duels(session, user.id)
    has_paid = user.subscription in (SubscriptionPlan.PRO, SubscriptionPlan.PREMIUM)

    cost_line = (
        "\n\n💎 Pro/Premium — бесплатно."
        if has_paid
        else f"\n\n🪙 Стоимость: <b>{DUEL_TOKEN_COST} токенов</b> (у тебя: {user.tokens})"
    )
    await call.message.answer(
        "⚔️ <b>Дуэль с другом</b>\n\n"
        "5 быстрых вопросов на твой уровень. Кто ответит больше и быстрее — побеждает.\n\n"
        f"<b>Твоя статистика:</b> 🏆 {stats['wins']} · 💀 {stats['losses']} · 🤝 {stats['draws']}\n"
        f"<b>Активных дуэлей:</b> {active} / {MAX_ACTIVE_DUELS_PER_USER}"
        + cost_line,
        reply_markup=_intro_kb(has_paid, user.tokens),
    )


@router.callback_query(F.data == "duel:stats")
async def cb_duel_stats(call: CallbackQuery, user: User, session: AsyncSession) -> None:
    await call.answer()
    stats = await get_user_stats(session, user.id)
    total = stats["wins"] + stats["losses"] + stats["draws"]
    wr = round(stats["wins"] / total * 100) if total else 0
    await call.message.answer(
        f"📊 <b>Статистика дуэлей</b>\n\n"
        f"🏆 Побед: <b>{stats['wins']}</b>\n"
        f"💀 Поражений: <b>{stats['losses']}</b>\n"
        f"🤝 Ничьих: <b>{stats['draws']}</b>\n"
        f"Всего: <b>{total}</b>  ·  Win-rate: <b>{wr}%</b>",
    )


@router.callback_query(F.data == "duel:create")
async def cb_duel_create(call: CallbackQuery, user: User, session: AsyncSession, state: FSMContext) -> None:
    await call.answer()
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except TelegramBadRequest:
        pass

    active = await count_active_duels(session, user.id)
    if active >= MAX_ACTIVE_DUELS_PER_USER:
        await call.message.answer(
            f"⚠️ У тебя уже <b>{active}</b> активных дуэлей. "
            f"Лимит — {MAX_ACTIVE_DUELS_PER_USER}. Заверши какие-то, прежде чем стартовать новую.",
        )
        return

    has_paid = user.subscription in (SubscriptionPlan.PRO, SubscriptionPlan.PREMIUM)
    if not has_paid:
        ok = await deduct_tokens(session, user, "duel")
        await session.commit()
        if not ok:
            await call.message.answer(
                f"🪙 Недостаточно токенов.\nНужно <b>{DUEL_TOKEN_COST}</b>, у тебя <b>{user.tokens}</b>.",
            )
            return

    wait = await call.message.answer("⚙️ Генерирую вопросы...")
    try:
        questions = await generate_duel_questions(user.level or "B1")
    except Exception as e:
        log.exception("generate_duel_questions failed: %s", e)
        await wait.delete()
        await call.message.answer("😕 Не удалось сгенерировать вопросы. Попробуй ещё раз.")
        return

    duel = await create_duel(session, user.id, user.level or "B1", questions)
    await session.commit()
    await wait.delete()

    me = await call.message.bot.me()
    await call.message.answer(
        f"⚔️ <b>Дуэль #{duel.id} создана!</b>\n\n"
        "Сейчас ты отвечаешь на 5 вопросов. Потом отправь ссылку другу — он ответит на ТЕ ЖЕ вопросы. "
        "Когда оба закончат, я объявлю победителя.\n\n"
        "<i>Чем быстрее правильный ответ — тем больше очков.</i>",
        reply_markup=_share_kb(duel.id, me.username),
    )

    await state.set_state(DuelState.in_progress)
    await _send_question(call.message, duel, 0, state)


# ── Cancel pending duel ───────────────────────────────────────────────────────

@router.callback_query(F.data.startswith("duel:cancel:"))
async def cb_duel_cancel(call: CallbackQuery, user: User, session: AsyncSession, state: FSMContext) -> None:
    duel_id = int(call.data.split(":")[-1])
    duel = await get_duel(session, duel_id)
    if not duel or duel.challenger_id != user.id:
        await call.answer("Нельзя отменить эту дуэль.", show_alert=True)
        return
    if duel.status != "pending":
        await call.answer("Дуэль уже идёт — отменить нельзя.", show_alert=True)
        return
    duel.status = "expired"
    await session.commit()
    await state.clear()
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except TelegramBadRequest:
        pass
    await call.message.answer(f"❌ Дуэль #{duel.id} отменена.")


# ── Accept / Decline ──────────────────────────────────────────────────────────

async def open_duel_acceptance(message: Message, user: User, session: AsyncSession, duel_id: int) -> None:
    """Called from /start deep link OR direct callback."""
    duel = await get_duel(session, duel_id)
    if not duel:
        await message.answer("⚠️ Такой дуэли не существует.")
        return
    if duel.challenger_id == user.id:
        await message.answer("⚠️ Это твоя собственная дуэль — нельзя принять вызов у самого себя.")
        return
    if duel.status == "done":
        await message.answer(_format_result(duel, user.id))
        return
    if duel.status == "expired":
        await message.answer("⚠️ Эта дуэль уже истекла.")
        return
    if duel.opponent_id and duel.opponent_id != user.id:
        await message.answer("⚠️ В этой дуэли уже играет другой человек.")
        return

    challenger = await session.get(User, duel.challenger_id)
    name = challenger.first_name if challenger else "соперник"
    if challenger and challenger.username:
        name += f" (@{challenger.username})"

    await message.answer(
        f"⚔️ <b>Вызов на дуэль!</b>\n\n"
        f"<b>{name}</b> вызывает тебя на 5 вопросов по английскому. "
        f"Уровень: <b>{duel.level}</b>.\n\n"
        f"Бесплатно — отвечать может кто угодно. Принимаешь?",
        reply_markup=_accept_kb(duel.id),
    )


@router.callback_query(F.data.startswith("duel:accept:"))
async def cb_duel_accept(call: CallbackQuery, user: User, session: AsyncSession, state: FSMContext) -> None:
    duel_id = int(call.data.split(":")[-1])
    duel = await get_duel(session, duel_id)
    if not duel:
        await call.answer("Дуэль не найдена.", show_alert=True)
        return
    if not await attach_opponent(session, duel, user.id):
        await call.answer("Не удалось присоединиться.", show_alert=True)
        return
    await session.commit()
    await call.answer()
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except TelegramBadRequest:
        pass

    # Notify challenger
    try:
        opp_name = user.first_name + (f" (@{user.username})" if user.username else "")
        await call.bot.send_message(
            duel.challenger_id,
            f"⚔️ <b>{opp_name}</b> принял твой вызов на дуэль #{duel.id}!",
        )
    except Exception:
        pass

    await call.message.answer(
        f"✅ Вызов принят! Дуэль #{duel.id} начинается.\n"
        "Отвечай быстро — за скорость даются бонусные очки.",
    )
    await state.set_state(DuelState.in_progress)
    await _send_question(call.message, duel, 0, state)


@router.callback_query(F.data.startswith("duel:decline:"))
async def cb_duel_decline(call: CallbackQuery, user: User, session: AsyncSession) -> None:
    duel_id = int(call.data.split(":")[-1])
    duel = await get_duel(session, duel_id)
    if not duel:
        await call.answer()
        return
    await call.answer()
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except TelegramBadRequest:
        pass
    await call.message.answer("Дуэль отклонена.")
    try:
        await call.bot.send_message(
            duel.challenger_id,
            f"💀 Твой соперник отклонил вызов на дуэль #{duel.id}.",
        )
    except Exception:
        pass


# ── Answer handler ────────────────────────────────────────────────────────────

@router.callback_query(F.data.startswith("duel:ans:"))
async def cb_duel_answer(call: CallbackQuery, user: User, session: AsyncSession, state: FSMContext) -> None:
    parts = call.data.split(":")
    duel_id = int(parts[2])
    q_idx = int(parts[3])
    answer = parts[4]

    duel = await get_duel(session, duel_id)
    if not duel:
        await call.answer("Дуэль не найдена.", show_alert=True)
        return
    if user.id not in (duel.challenger_id, duel.opponent_id):
        await call.answer("Это не твоя дуэль.", show_alert=True)
        return

    # Already answered this question?
    my_answers = duel.challenger_answers if user.id == duel.challenger_id else duel.opponent_answers
    if any(a.get("idx") == q_idx for a in (my_answers or [])):
        await call.answer("Уже отвечал на этот вопрос.", show_alert=False)
        return

    data = await state.get_data()
    started = data.get("q_started_at")
    time_ms = int(time.time() * 1000) - started if started else 10000

    result = await submit_answer(session, duel, user.id, q_idx, answer, time_ms)
    await session.commit()
    await call.answer("✅ Верно!" if result["correct"] else "❌ Неверно")

    # Show feedback briefly
    q = duel.questions[q_idx]
    correct_letter = q["correct"]
    correct_text = q["options"][correct_letter]
    feedback = (
        f"{'✅ Правильно!' if result['correct'] else '❌ Неверно.'}\n"
        f"<i>Ответ: {correct_letter}. {correct_text}</i>"
    )
    if q.get("hint"):
        feedback += f"\n<tg-spoiler>{q['hint']}</tg-spoiler>"
    try:
        await call.message.edit_text(
            _format_question(q, q_idx, len(duel.questions)) + "\n\n" + feedback,
            reply_markup=None,
        )
    except TelegramBadRequest:
        pass

    # Next question or finish
    my_answers = duel.challenger_answers if user.id == duel.challenger_id else duel.opponent_answers
    if len(my_answers) >= len(duel.questions):
        await state.clear()
        await _finalize_for_user(call.message, user, session, duel)
        # If both done — notify the other side (in background)
        if duel.status == "done":
            asyncio.create_task(_notify_other_side(call.bot, duel, user.id))
    else:
        await _send_question(call.message, duel, q_idx + 1, state)
