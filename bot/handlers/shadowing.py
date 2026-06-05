from io import BytesIO

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import (
    BufferedInputFile,
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)
from loguru import logger
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from bot.filters.admin import ADMIN_ID
from bot.states.onboarding import Shadowing
from db.models import ShadowingSession, SubscriptionPlan, User
from db.session import async_session_maker
from services.shadowing_service import format_shadow_result, generate_shadow_phrase, score_shadow
from services.token_service import TOKEN_COSTS, deduct_tokens
from services.voice_service import english_only, tts, tts_text, transcribe
from services.xp_service import XP_REWARDS, award_xp

router = Router()

_PAID_PLANS = {SubscriptionPlan.PRO, SubscriptionPlan.PREMIUM}
_TOKEN_COST = TOKEN_COSTS["shadowing"]


def _shadow_menu_kb(has_tokens: bool) -> InlineKeyboardMarkup:
    rows = [[InlineKeyboardButton(text="▶️ Начать", callback_data="shadow:start")]]
    if has_tokens:
        rows.append([InlineKeyboardButton(
            text=f"🪙 Потратить {_TOKEN_COST} токенов",
            callback_data="shadow:token_start",
        )])
    rows.append([InlineKeyboardButton(text="💎 Обновить тариф", callback_data="profile:plans")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def _attempt_kb(phrase: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="⏭ Пропустить", callback_data="shadow:skip")],
        [InlineKeyboardButton(text="❌ Выйти", callback_data="shadow:exit")],
    ])


def _result_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔄 Ещё раз (та же фраза)", callback_data="shadow:retry")],
        [InlineKeyboardButton(text="▶️ Следующая фраза",       callback_data="shadow:next")],
        [InlineKeyboardButton(text="📸 Карточка результата",    callback_data="shadow:card")],
        [InlineKeyboardButton(text="❌ Выйти",                  callback_data="shadow:exit")],
    ])


async def _send_phrase(message: Message, phrase: str, state: FSMContext) -> None:
    """Send phrase as text + TTS, set FSM state."""
    await state.set_state(Shadowing.waiting_attempt)
    await state.update_data(phrase=phrase)

    await message.answer(
        f"🎙 <b>Повтори за ботом:</b>\n\n"
        f"<b><i>{phrase}</i></b>\n\n"
        "<i>Отправь голосовое сообщение с этой фразой</i>",
        reply_markup=_attempt_kb(phrase),
    )
    # TTS in background
    try:
        ogg = await tts(tts_text(phrase))
        await message.answer_voice(BufferedInputFile(ogg, filename="phrase.ogg"))
    except Exception as e:
        logger.warning(f"Shadowing TTS error: {e}")


# ── Entry point ───────────────────────────────────────────────────────────────

@router.callback_query(F.data == "shadow:menu")
async def cb_shadow_menu(call: CallbackQuery, user: User) -> None:
    await call.answer()
    is_paid = user.subscription in _PAID_PLANS or user.id == ADMIN_ID

    if is_paid:
        await call.message.answer(
            "🎙 <b>Shadowing Mode</b>\n\n"
            "Бот произносит фразу — ты повторяешь голосом.\n"
            "Получаешь оценку точности и список ошибок.\n\n"
            "<i>Доступно: Pro и Premium</i>",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="▶️ Начать", callback_data="shadow:start")],
                [InlineKeyboardButton(text="❌ Закрыть", callback_data="shadow:exit")],
            ]),
        )
    else:
        await call.message.answer(
            "🎙 <b>Shadowing Mode</b>\n\n"
            "Повторяй фразы за ботом и получай оценку произношения.\n\n"
            f"Доступно на <b>Pro / Premium</b> или за <b>{_TOKEN_COST} токенов</b> за сессию.",
            reply_markup=_shadow_menu_kb(user.tokens >= _TOKEN_COST),
        )


@router.callback_query(F.data == "shadow:start")
async def cb_shadow_start(call: CallbackQuery, user: User, session: AsyncSession, state: FSMContext) -> None:
    await call.answer()
    is_paid = user.subscription in _PAID_PLANS or user.id == ADMIN_ID

    if not is_paid:
        await call.answer("Только для Pro / Premium", show_alert=True)
        return

    await call.message.answer("⏳ Генерирую фразу...")
    try:
        phrase = await generate_shadow_phrase(user.level or "B1")
    except Exception as e:
        logger.error(f"Shadow phrase gen error: {e}")
        await call.message.answer("❌ Не удалось сгенерировать фразу, попробуй позже.")
        return

    await _send_phrase(call.message, phrase, state)


@router.callback_query(F.data == "shadow:token_start")
async def cb_shadow_token_start(call: CallbackQuery, user: User, session: AsyncSession, state: FSMContext) -> None:
    await call.answer()
    ok = await deduct_tokens(session, user, "shadowing")
    if not ok:
        await call.answer(f"Недостаточно токенов (нужно {_TOKEN_COST})", show_alert=True)
        return
    await session.commit()

    await call.message.answer(f"🪙 Списано {_TOKEN_COST} токенов. Генерирую фразу...")
    try:
        phrase = await generate_shadow_phrase(user.level or "B1")
    except Exception as e:
        logger.error(f"Shadow phrase gen error: {e}")
        await call.message.answer("❌ Не удалось сгенерировать фразу.")
        return

    await _send_phrase(call.message, phrase, state)


# ── Accept voice attempt ──────────────────────────────────────────────────────

@router.message(Shadowing.waiting_attempt, F.voice)
async def msg_shadow_attempt(message: Message, user: User, session: AsyncSession, state: FSMContext) -> None:
    data = await state.get_data()
    phrase = data.get("phrase", "")

    await message.bot.send_chat_action(message.chat.id, "typing")

    # Download and transcribe
    file = await message.bot.get_file(message.voice.file_id)
    buf = BytesIO()
    await message.bot.download_file(file.file_path, buf)
    ogg_bytes = buf.getvalue()

    try:
        attempt_text, _ = await transcribe(ogg_bytes)
    except Exception as e:
        logger.error(f"Shadow STT error: {e}")
        await message.answer("❌ Не удалось распознать речь. Попробуй ещё раз.")
        return

    if not attempt_text:
        await message.answer("🎤 Не удалось распознать. Говори чётче.")
        return

    result = score_shadow(phrase, attempt_text)
    score = result["score"]

    # Save session
    async with async_session_maker() as db:
        db.add(ShadowingSession(
            user_id=user.id,
            phrase=phrase,
            attempt=attempt_text,
            score=score,
            wrong_words=result["wrong_words"],
        ))
        await db.commit()

    # XP
    xp_action = "shadow_good" if score >= 70 else "shadow_attempt"
    await award_xp(session, user, xp_action)
    await session.commit()

    await state.update_data(last_score=score)

    await message.answer(
        f"👂 <b>Ты сказал:</b> <i>{attempt_text}</i>\n\n"
        + format_shadow_result(phrase, result),
        reply_markup=_result_kb(),
    )


@router.message(Shadowing.waiting_attempt)
async def msg_shadow_text_attempt(message: Message) -> None:
    await message.answer("🎙 Отправь <b>голосовое</b> сообщение с фразой.")


# ── Result actions ────────────────────────────────────────────────────────────

@router.callback_query(F.data == "shadow:retry")
async def cb_shadow_retry(call: CallbackQuery, user: User, state: FSMContext) -> None:
    await call.answer()
    data = await state.get_data()
    phrase = data.get("phrase", "")
    if not phrase:
        await call.message.answer("❌ Фраза не найдена, начни новую сессию.")
        return
    await _send_phrase(call.message, phrase, state)


@router.callback_query(F.data == "shadow:next")
async def cb_shadow_next(call: CallbackQuery, user: User, session: AsyncSession, state: FSMContext) -> None:
    await call.answer()
    await call.message.answer("⏳ Генерирую следующую фразу...")
    try:
        phrase = await generate_shadow_phrase(user.level or "B1")
    except Exception as e:
        logger.error(f"Shadow next phrase error: {e}")
        await call.message.answer("❌ Не удалось сгенерировать фразу.")
        return
    await _send_phrase(call.message, phrase, state)


@router.callback_query(F.data == "shadow:skip")
async def cb_shadow_skip(call: CallbackQuery, user: User, state: FSMContext) -> None:
    await call.answer()
    await call.message.answer("⏳ Генерирую следующую фразу...")
    try:
        phrase = await generate_shadow_phrase(user.level or "B1")
    except Exception as e:
        await call.message.answer("❌ Не удалось сгенерировать фразу.")
        return
    await _send_phrase(call.message, phrase, state)


@router.callback_query(F.data == "shadow:exit")
async def cb_shadow_exit(call: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    try:
        await call.answer()
        await call.message.edit_reply_markup(reply_markup=None)
    except Exception:
        pass
    await call.message.answer("👍 Сессия завершена.")


# ── Story card ────────────────────────────────────────────────────────────────

@router.callback_query(F.data == "shadow:card")
async def cb_shadow_card(call: CallbackQuery, user: User, session: AsyncSession) -> None:
    await call.answer()
    from services.story_cards import render_shadowing

    rows = (await session.execute(
        select(ShadowingSession)
        .where(ShadowingSession.user_id == user.id)
        .order_by(ShadowingSession.created_at.desc())
        .limit(20)
    )).scalars().all()

    if not rows:
        await call.answer("Нет данных для карточки", show_alert=True)
        return

    avg_score = round(sum(r.score for r in rows) / len(rows))
    best_score = max(r.score for r in rows)
    total = len(rows)

    try:
        png = render_shadowing(score=avg_score, sessions=total, best=best_score)
        await call.message.answer_photo(
            BufferedInputFile(png, filename="shadowing.png"),
            caption=f"🎙 Shadowing Score: {avg_score}/100  ·  {total} сессий  ·  лучший {best_score}/100",
        )
    except Exception as e:
        await call.message.answer(f"❌ Не удалось сгенерировать карточку: {e}")
