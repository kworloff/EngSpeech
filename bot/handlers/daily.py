from datetime import date

from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message
from sqlalchemy.ext.asyncio import AsyncSession

from bot.states.onboarding import DailyQuiz
from db.models import User
from services.daily_service import daily_quiz, phrase_of_day, word_of_day
from services.vocab_service import save_words
from services.xp_service import XP_REWARDS, award_xp

router = Router()

# In-memory daily cache: (user_id, date) -> {"word": ..., "phrase": ..., "quiz": [...]}
_cache: dict[tuple, dict] = {}


def _today_cache(user_id: int) -> dict:
    key = (user_id, date.today().isoformat())
    if key not in _cache:
        _cache[key] = {}
    return _cache[key]


def _done_key() -> str:
    return f"daily_done_{date.today().isoformat()}"


def _get_done(user: User) -> set:
    return set((user.activity_log or {}).get(_done_key(), []))


def _mark_done(user: User, task: str) -> None:
    key = _done_key()
    log = dict(user.activity_log or {})
    done = set(log.get(key, []))
    done.add(task)
    log[key] = list(done)
    user.activity_log = log


def _daily_kb(done: set, checkin_done: bool, checkin_topic: str | None, checkin_streak: int) -> InlineKeyboardMarkup:
    def btn(emoji: str, label: str, task: str, cb: str, style: str | None = None):
        prefix = "✅ " if task in done else ""
        kwargs = {"text": f"{prefix}{emoji} {label}", "callback_data": cb}
        if style:
            kwargs["style"] = style
        return InlineKeyboardButton(**kwargs)

    rows = [
        [btn("📖", "Слово дня",  "word",   "daily:word",   "primary")],
        [btn("💬", "Фраза дня",  "phrase", "daily:phrase")],
        [btn("🧠", "Мини-тест",  "quiz",   "daily:quiz",   "success")],
    ]

    # Check-in section
    if checkin_topic:
        if checkin_done:
            rows.append([InlineKeyboardButton(
                text="✅ Check-in выполнен",
                callback_data="checkin:menu",
            )])
        else:
            rows.append([InlineKeyboardButton(
                text="🌅 Начать Check-in",
                callback_data="checkin:start_direct",
                style="success",
            )])
    else:
        rows.append([InlineKeyboardButton(
            text="🌅 Настроить Daily Check-in",
            callback_data="checkin:set_topic",
        )])

    return InlineKeyboardMarkup(inline_keyboard=rows)


def _daily_screen_text(user: User) -> str:
    done = _get_done(user)
    all_done = {"word", "phrase", "quiz"}.issubset(done)
    streak = user.checkin_streak or 0
    streak_line = f"\n🔥 Стрик: <b>{streak} дн.</b>" if streak > 0 else ""
    status = "✅ Все задания выполнены!" if all_done else f"Уровень: <b>{user.level}</b>"
    return (
        "📅 <b>Задания на сегодня</b>\n\n"
        f"{status}{streak_line}\n\n"
        "Слово, фраза и мини-тест — каждый день новые. Check-in — 3 вопроса по твоей теме."
    )


async def _send_daily_menu(target: Message, user: User) -> None:
    done = _get_done(user)
    checkin_done = user.checkin_last_date == date.today() if user.checkin_last_date else False
    await target.answer(
        _daily_screen_text(user),
        reply_markup=_daily_kb(done, checkin_done, user.checkin_topic, user.checkin_streak or 0),
    )


@router.callback_query(F.data == "daily:menu")
async def cb_daily_menu(call: CallbackQuery, user: User) -> None:
    await call.answer()
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except Exception:
        pass
    await _send_daily_menu(call.message, user)


@router.callback_query(F.data == "checkin:start_direct")
async def cb_checkin_start_direct(call: CallbackQuery, user: User, state: FSMContext) -> None:
    from bot.handlers.checkin import cb_checkin_start
    await cb_checkin_start(call, user, state)


@router.callback_query(F.data == "daily:word")
async def cb_word(call: CallbackQuery, user: User, session: AsyncSession) -> None:
    if "word" in _get_done(user):
        await call.answer("✅ Слово дня уже получено. Возвращайся завтра!", show_alert=True)
        return
    await call.answer()
    cache = _today_cache(user.id)

    if "word" not in cache:
        await call.message.bot.send_chat_action(call.message.chat.id, "typing")
        try:
            cache["word"] = await word_of_day(user.level, user.weak_topics or [])
        except Exception:
            await call.message.answer("❌ Не удалось загрузить слово дня. Попробуй позже.")
            return

    w = cache["word"]
    _mark_done(user, "word")
    level_up = await award_xp(session, user, "daily_word")
    await session.commit()

    example_ru = w.get("example_ru", "")
    spoiler = f"\n🇷🇺 <tg-spoiler>{example_ru}</tg-spoiler>" if example_ru else ""
    await call.message.answer(
        f"📖 <b>Слово дня</b>\n\n"
        f"<b>{w.get('word', '')}</b>  <i>{w.get('transcription', '')}</i>\n"
        f"🇷🇺 {w.get('translation', '')}\n\n"
        f"💬 <i>{w.get('example', '')}</i>{spoiler}\n\n"
        f"💡 {w.get('tip', '')}\n\n"
        f"<i>+{XP_REWARDS['daily_word']} XP</i>"
    )
    if level_up:
        await call.message.answer(f"🎉 <b>Новый уровень {level_up}!</b>")


@router.callback_query(F.data == "daily:phrase")
async def cb_phrase(call: CallbackQuery, user: User, session: AsyncSession) -> None:
    if "phrase" in _get_done(user):
        await call.answer("✅ Фраза дня уже получена. Возвращайся завтра!", show_alert=True)
        return
    await call.answer()
    cache = _today_cache(user.id)

    if "phrase" not in cache:
        await call.message.bot.send_chat_action(call.message.chat.id, "typing")
        try:
            cache["phrase"] = await phrase_of_day(user.level)
        except Exception:
            await call.message.answer("❌ Не удалось загрузить фразу дня. Попробуй позже.")
            return

    p = cache["phrase"]
    _mark_done(user, "phrase")
    level_up = await award_xp(session, user, "daily_phrase")
    await session.commit()

    await call.message.answer(
        f"💬 <b>Фраза дня</b>\n\n"
        f"<b>{p.get('phrase', '')}</b>\n"
        f"🇷🇺 {p.get('russian', '')}\n\n"
        f"📝 {p.get('meaning', '')}\n\n"
        f"💬 <i>{p.get('example', '')}</i>\n\n"
        f"<i>+{XP_REWARDS['daily_phrase']} XP</i>"
    )
    if level_up:
        await call.message.answer(f"🎉 <b>Новый уровень {level_up}!</b>")


@router.callback_query(F.data == "daily:quiz")
async def cb_quiz_start(call: CallbackQuery, user: User, state: FSMContext) -> None:
    if "quiz" in _get_done(user):
        await call.answer("✅ Мини-тест уже пройден. Возвращайся завтра!", show_alert=True)
        return
    await call.answer()
    cache = _today_cache(user.id)

    if "quiz" not in cache:
        await call.message.bot.send_chat_action(call.message.chat.id, "typing")
        try:
            cache["quiz"] = await daily_quiz(user.level, user.weak_topics or [])
        except Exception:
            await call.message.answer("❌ Не удалось загрузить тест. Попробуй позже.")
            return

    questions = cache["quiz"]
    if not questions:
        await call.message.answer("❌ Тест недоступен. Попробуй позже.")
        return

    await state.set_state(DailyQuiz.answering)
    await state.update_data(questions=questions, current=0, score=0)
    await _show_question(call.message, questions, 0)


async def _show_question(message: Message, questions: list, idx: int) -> None:
    q = questions[idx]
    choices = q.get("choices", [])
    letters = ["A", "B", "C", "D"]
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=f"{letters[i]}  {c}", callback_data=f"dq:{i}")]
        for i, c in enumerate(choices[:4])
    ])
    await message.answer(
        f"🧠 <b>Вопрос {idx + 1}/5</b>\n\n{q.get('q', '')}",
        reply_markup=kb,
    )


@router.callback_query(F.data.startswith("dq:"), DailyQuiz.answering)
async def cb_quiz_answer(call: CallbackQuery, user: User, session: AsyncSession, state: FSMContext) -> None:
    chosen = int(call.data.split(":")[1])
    data = await state.get_data()
    questions: list = data["questions"]
    current: int = data["current"]
    score: int = data["score"]

    q = questions[current]
    correct = q.get("correct", 0)
    is_correct = chosen == correct
    explanation = q.get("explanation", "")

    if is_correct:
        score += 1
        alert = "✅ Верно!"
    else:
        correct_word = q["choices"][correct].strip()
        alert = f"❌ Неверно — правильный: {correct_word}"
        # Auto-add wrong answer's correct word to vocabulary
        example = q.get("q", "").replace("______", correct_word).replace("_____", correct_word)
        await save_words(session, user.id, [{
            "word": correct_word,
            "translation": explanation or correct_word,
            "transcription": None,
            "example": example,
        }])

    if explanation:
        alert += f"\n\n💡 {explanation}"

    await call.answer(alert, show_alert=True)

    try:
        await call.message.delete()
    except TelegramBadRequest:
        pass

    current += 1
    if current < len(questions):
        await state.update_data(current=current, score=score)
        await _show_question(call.message, questions, current)
    else:
        await state.clear()
        pct = score * 100 // len(questions)
        emoji = "🏆" if score == 5 else ("👍" if score >= 3 else "💪")

        _mark_done(user, "quiz")
        level_up = await award_xp(session, user, "daily_quiz_complete")
        await session.commit()

        await call.message.answer(
            f"{emoji} <b>Тест завершён!</b>\n\n"
            f"Результат: <b>{score}/5</b>  ({pct}%)\n"
            f"+<b>{XP_REWARDS['daily_quiz_complete']} XP</b>\n\n"
            + ("Отлично! Так держать 🚀" if score >= 4 else "Практикуйся в чате — будет лучше!")
        )
        if level_up:
            await call.message.answer(f"🎉 <b>Новый уровень {level_up}!</b>")
