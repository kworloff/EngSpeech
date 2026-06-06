import re

from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import (
    BufferedInputFile,
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)
from sqlalchemy.ext.asyncio import AsyncSession

from bot.states.onboarding import Interview
from db.models import SubscriptionPlan, User
from services.ai_service import INTERVIEW_TRACKS, interview_final_report, interview_open, interview_reply
from services.story_cards import render_interview
from services.token_service import TOKEN_COSTS, deduct_tokens
from services.xp_service import award_xp

router = Router()

TOTAL_Q = 5
INTERVIEW_COST = TOKEN_COSTS["interview"]

_METRICS_RE = re.compile(r"\[\[INTERVIEW:star=(\d+);vocab=(\d+);grammar=(\d+);fluency=(\d+)\]\]")


def _tracks_kb() -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(
            text=f"{t['emoji']} {t['name']} — {t['desc']}",
            callback_data=f"interview:track:{tid}",
        )]
        for tid, t in INTERVIEW_TRACKS.items()
    ]
    rows.append([InlineKeyboardButton(text="← Назад", callback_data="interview:back")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def _stop_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🛑 Завершить", callback_data="interview:stop")],
    ])


def _share_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📸 Поделиться результатом", callback_data="interview:share")],
    ])


def _parse_scores(text: str) -> dict | None:
    m = _METRICS_RE.search(text)
    if not m:
        return None
    return {"star": int(m.group(1)), "vocab": int(m.group(2)),
            "grammar": int(m.group(3)), "fluency": int(m.group(4))}


def _strip_tags(text: str) -> str:
    return _METRICS_RE.sub("", text).replace("[[INTERVIEW_DONE]]", "").strip()


def _calc_total(scores: list[dict]) -> int:
    if not scores:
        return 0
    avg = lambda key, mx: sum(s[key] for s in scores) / len(scores) / mx
    return round(
        avg("grammar", 10) * 30 +
        avg("fluency", 10) * 30 +
        avg("star", 10) * 25 +
        avg("vocab", 5) * 15
    )


@router.callback_query(F.data == "interview:open")
async def cb_interview_open(call: CallbackQuery, user: User, session: AsyncSession) -> None:
    await call.answer()
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except TelegramBadRequest:
        pass

    is_paid = user.subscription in (SubscriptionPlan.PRO, SubscriptionPlan.PREMIUM)
    cost_line = "" if is_paid else f"\n\n🪙 Стоимость: <b>{INTERVIEW_COST} токенов</b> за сессию (у тебя: {user.tokens})"

    await call.message.answer(
        "💼 <b>AI Mock Interview</b>\n\n"
        "Реальное собеседование на английском — с вопросами, оценкой каждого ответа и итоговым отчётом.\n\n"
        "Выбери трек:" + cost_line,
        reply_markup=_tracks_kb(),
    )


@router.callback_query(F.data == "interview:back")
async def cb_interview_back(call: CallbackQuery) -> None:
    try:
        await call.message.delete()
    except TelegramBadRequest:
        pass
    await call.answer()


@router.callback_query(F.data.startswith("interview:track:"))
async def cb_interview_track(call: CallbackQuery, user: User, session: AsyncSession, state: FSMContext) -> None:
    track_id = call.data.split(":")[-1]
    if track_id not in INTERVIEW_TRACKS:
        await call.answer("Неизвестный трек.", show_alert=True)
        return

    await call.answer()
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except TelegramBadRequest:
        pass

    # Access check: Pro/Premium free; others pay tokens
    is_paid = user.subscription in (SubscriptionPlan.PRO, SubscriptionPlan.PREMIUM)
    if not is_paid:
        ok = await deduct_tokens(session, user, "interview")
        await session.commit()
        if not ok:
            await call.message.answer(
                f"🪙 Недостаточно токенов для Mock Interview.\n"
                f"Нужно <b>{INTERVIEW_COST}</b>, у тебя <b>{user.tokens}</b>.\n\n"
                f"Пополни баланс в разделе 💎 Тарифы.",
            )
            return

    track = INTERVIEW_TRACKS[track_id]
    wait = await call.message.answer("💼 Готовлю собеседование...")

    try:
        opening = await interview_open(track_id, user.level, TOTAL_Q)
    except Exception:
        await wait.delete()
        await call.message.answer("😕 Не удалось начать собеседование. Попробуй ещё раз.")
        return

    await wait.delete()
    await state.set_state(Interview.in_progress)
    await state.update_data(
        track_id=track_id,
        history=[{"role": "assistant", "content": opening}],
        scores=[],
        q_num=1,
    )

    await call.message.answer(
        opening + f"\n\n<i>Вопрос 1 из {TOTAL_Q}</i>",
        reply_markup=_stop_kb(),
    )


@router.message(StateFilter(Interview.in_progress), F.text & ~F.text.startswith("/"))
async def handle_interview_answer(message: Message, user: User, session: AsyncSession, state: FSMContext) -> None:
    data = await state.get_data()
    track_id = data.get("track_id", "general")
    history: list[dict] = data.get("history", [])
    scores: list[dict] = data.get("scores", [])
    q_num: int = data.get("q_num", 1)

    history.append({"role": "user", "content": message.text})

    wait = await message.answer("💭 Оцениваю ответ...")

    try:
        reply = await interview_reply(history, track_id, user.level, q_num, TOTAL_Q)
    except Exception as e:
        import logging
        logging.getLogger(__name__).exception("interview_reply failed: %s", e)
        await wait.delete()
        await message.answer("😕 Ошибка. Попробуй ответить ещё раз.")
        return

    await wait.delete()

    score = _parse_scores(reply)
    if score:
        scores = scores + [score]
    clean = _strip_tags(reply)
    is_done = "[[INTERVIEW_DONE]]" in reply

    history.append({"role": "assistant", "content": reply})
    await state.update_data(history=history, scores=scores, q_num=q_num + 1)

    if is_done:
        await message.answer(clean)
        await _finish_interview(message, user, session, state, track_id, scores)
    else:
        await message.answer(
            clean + f"\n\n<i>Вопрос {min(q_num + 1, TOTAL_Q)} из {TOTAL_Q}</i>",
            reply_markup=_stop_kb(),
        )


@router.callback_query(F.data == "interview:stop", StateFilter(Interview.in_progress))
async def cb_interview_stop(call: CallbackQuery, user: User, session: AsyncSession, state: FSMContext) -> None:
    await call.answer()
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except TelegramBadRequest:
        pass

    data = await state.get_data()
    track_id = data.get("track_id", "general")
    scores: list[dict] = data.get("scores", [])

    if not scores:
        await state.clear()
        await call.message.answer("Собеседование отменено.")
        return

    await _finish_interview(call.message, user, session, state, track_id, scores)


async def _finish_interview(
    message: Message,
    user: User,
    session: AsyncSession,
    state: FSMContext,
    track_id: str,
    scores: list[dict],
) -> None:
    await state.clear()

    total = _calc_total(scores)
    track = INTERVIEW_TRACKS[track_id]

    # XP
    xp = 10 + (20 if total >= 75 else (10 if total >= 55 else 0))
    await award_xp(session, user, xp, f"mock_interview_{track_id}")
    await session.commit()

    wait = await message.answer("📊 Составляю итоговый отчёт...")
    try:
        report = await interview_final_report(track_id, user.level, scores, len(scores))
    except Exception:
        report = (
            f"🏆 <b>Итоги Mock Interview — {track['name']}</b>\n\n"
            f"<b>Общий скор: {total}/100</b>\n\n"
            f"Молодец, что прошёл собеседование! Продолжай практиковаться."
        )
    await wait.delete()

    avg_g = round(sum(s["grammar"] for s in scores) / len(scores) * 10) if scores else 0
    avg_f = round(sum(s["fluency"] for s in scores) / len(scores) * 10) if scores else 0
    avg_s = round(sum(s["star"] for s in scores) / len(scores) * 10) if scores else 0

    await message.answer(
        report + f"\n\n⭐ +{xp} XP",
        reply_markup=_share_kb(),
    )

    # Save for share card
    from services.context_store import _r
    import json
    await _r().setex(
        f"interview_result:{user.id}",
        3600,
        json.dumps({"track": track["name"], "score": total,
                    "grammar": avg_g, "fluency": avg_f, "star": avg_s}),
    )


@router.callback_query(F.data == "interview:share")
async def cb_interview_share(call: CallbackQuery, user: User) -> None:
    await call.answer()
    from services.context_store import _r
    import json

    raw = await _r().get(f"interview_result:{user.id}")
    if not raw:
        await call.answer("Результат недоступен. Пройди собеседование заново.", show_alert=True)
        return

    data = json.loads(raw)
    img_bytes = render_interview(
        track_name=data["track"],
        score=data["score"],
        grammar=data["grammar"],
        fluency=data["fluency"],
        star=data["star"],
    )
    await call.message.answer_photo(
        BufferedInputFile(img_bytes, filename="interview.png"),
        caption=f"💼 Mock Interview — {data['track']}\nСкор: {data['score']}/100 · @engspeech_bot",
    )
