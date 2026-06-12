from datetime import date, timezone
from datetime import datetime

from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

from bot.states.onboarding import DailyCheckin
from db.models import SubscriptionPlan, User
from services.checkin_service import evaluate_checkin_answer, generate_checkin_questions
from services.xp_service import XP_REWARDS, award_xp
from sqlalchemy.ext.asyncio import AsyncSession

router = Router()

_PAYWALL_PLANS = {SubscriptionPlan.BASIC, SubscriptionPlan.PRO, SubscriptionPlan.PREMIUM}


def _checkin_menu_kb(topic: str | None, done_today: bool) -> InlineKeyboardMarkup:
    rows = []
    if not done_today and topic:
        rows.append([InlineKeyboardButton(
            text="▶️ Начать Check-in",
            callback_data="checkin:start",
            style="success",
        )])
    if topic:
        rows.append([InlineKeyboardButton(
            text=f"📌 Тема: {topic[:30]}{'…' if len(topic) > 30 else ''}",
            callback_data="checkin:set_topic",
        )])
    else:
        rows.append([InlineKeyboardButton(
            text="➕ Выбрать тему",
            callback_data="checkin:set_topic",
            style="primary",
        )])
    rows.append([InlineKeyboardButton(text="✖️ Закрыть", callback_data="checkin:close")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def _done_today(user: User) -> bool:
    if user.checkin_last_date is None:
        return False
    return user.checkin_last_date == date.today()


def _checkin_status_text(user: User) -> str:
    topic = user.checkin_topic
    streak = user.checkin_streak
    done = _done_today(user)

    streak_line = ""
    if streak > 1:
        days = f"{streak} {'день' if streak == 1 else 'дня' if 2 <= streak <= 4 else 'дней'}"
        streak_line = f"\n🔥 Check-in стрик: <b>{days}</b>"

    if not topic:
        return (
            "🌅 <b>Daily Check-in</b>\n\n"
            "Каждый день бот задаёт тебе <b>3 вопроса</b> на твою тему — ты отвечаешь по-английски.\n"
            "Получаешь фидбек по грамматике, лексике и naturalness.\n\n"
            "Выбери тему чтобы начать — работа, спорт, путешествия, что угодно."
        )

    status = "✅ Выполнен сегодня" if done else "⏳ Ещё не выполнен сегодня"
    return (
        f"🌅 <b>Daily Check-in</b>\n\n"
        f"Тема: <b>{topic}</b>\n"
        f"Статус: {status}{streak_line}\n\n"
        f"Каждый день — 3 вопроса, фидбек по каждому ответу и <b>+{XP_REWARDS['checkin_complete']} XP</b>.\n"
        f"Push-напоминание в 9:00 МСК."
    )


@router.callback_query(F.data == "checkin:menu")
async def cb_checkin_menu(call: CallbackQuery, user: User) -> None:
    await call.answer()
    if user.subscription not in _PAYWALL_PLANS and user.id != 988329138:
        await call.message.answer(
            "🌅 <b>Daily Check-in</b> — доступно на Basic и выше.\n\n"
            "Ежедневные разговорные практики: 3 вопроса → фидбек → стрик.",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
                InlineKeyboardButton(text="💎 Оформить подписку", callback_data="profile:plans", style="success")
            ]]),
        )
        return

    text = _checkin_status_text(user)
    done = _done_today(user)
    await call.message.answer(text, reply_markup=_checkin_menu_kb(user.checkin_topic, done))


@router.callback_query(F.data == "checkin:close")
async def cb_checkin_close(call: CallbackQuery) -> None:
    await call.answer()
    try:
        await call.message.delete()
    except TelegramBadRequest:
        pass


@router.callback_query(F.data == "checkin:set_topic")
async def cb_set_topic(call: CallbackQuery, user: User, state: FSMContext) -> None:
    await call.answer()
    if user.subscription not in _PAYWALL_PLANS and user.id != 988329138:
        await call.answer("Доступно на Basic+", show_alert=True)
        return
    await state.set_state(DailyCheckin.setting_topic)
    await call.message.answer(
        "📌 <b>Напиши свою тему для Daily Check-in</b>\n\n"
        "Это может быть что угодно: работа, путешествия, спорт, музыка, кино, технологии...\n\n"
        "Вопросы каждый день будут адаптированы под эту тему.",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text="✖️ Отмена", callback_data="checkin:cancel_setup")
        ]]),
    )


@router.callback_query(F.data == "checkin:cancel_setup")
async def cb_cancel_setup(call: CallbackQuery, state: FSMContext) -> None:
    await call.answer()
    await state.clear()
    try:
        await call.message.delete()
    except TelegramBadRequest:
        pass


@router.message(DailyCheckin.setting_topic)
async def msg_set_topic(message: Message, user: User, session: AsyncSession, state: FSMContext) -> None:
    topic = message.text.strip()[:200] if message.text else None
    if not topic:
        await message.answer("Напиши тему текстом.")
        return

    user.checkin_topic = topic
    await session.commit()
    await state.clear()

    done = _done_today(user)
    await message.answer(
        f"✅ Тема сохранена: <b>{topic}</b>\n\n"
        f"Теперь каждый день в 9:00 МСК тебя будет ждать check-in по этой теме.",
        reply_markup=_checkin_menu_kb(topic, done),
    )


@router.callback_query(F.data == "checkin:start")
async def cb_checkin_start(call: CallbackQuery, user: User, state: FSMContext) -> None:
    await call.answer()

    if user.subscription not in _PAYWALL_PLANS and user.id != 988329138:
        await call.answer("Доступно на Basic+", show_alert=True)
        return

    if not user.checkin_topic:
        await call.answer("Сначала выбери тему.", show_alert=True)
        return

    if _done_today(user):
        await call.answer("✅ Check-in уже выполнен сегодня. Возвращайся завтра!", show_alert=True)
        return

    await call.message.bot.send_chat_action(call.message.chat.id, "typing")
    try:
        questions = await generate_checkin_questions(user.checkin_topic, user.level)
    except Exception:
        await call.message.answer("❌ Не удалось загрузить вопросы. Попробуй позже.")
        return

    if not questions or len(questions) < 1:
        await call.message.answer("❌ Не удалось сгенерировать вопросы. Попробуй позже.")
        return

    await state.set_state(DailyCheckin.answering)
    await state.update_data(questions=questions, current=0, answers=[])

    await _ask_question(call.message, questions, 0, total=len(questions))


async def _ask_question(message: Message, questions: list, idx: int, total: int) -> None:
    q = questions[idx]
    kb = InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="⏭ Пропустить", callback_data=f"checkin:skip:{idx}")
    ]])
    await message.answer(
        f"🌅 <b>Check-in · Вопрос {idx + 1}/{total}</b>\n\n"
        f"<b>{q}</b>\n\n"
        f"<i>Ответь на английском — голосом или текстом</i>",
        reply_markup=kb,
    )


@router.message(DailyCheckin.answering, F.text)
async def msg_checkin_answer(message: Message, user: User, session: AsyncSession, state: FSMContext) -> None:
    answer = message.text.strip()
    if len(answer.split()) < 2:
        await message.answer("Напиши хотя бы пару слов по-английски 😊")
        return

    data = await state.get_data()
    questions: list = data["questions"]
    current: int = data["current"]
    answers: list = data.get("answers", [])

    await message.bot.send_chat_action(message.chat.id, "typing")
    try:
        feedback = await evaluate_checkin_answer(questions[current], answer, user.level, native_lang=user.native_lang or "ru")
    except Exception:
        feedback = "✅ Ответ принят!"

    answers.append(answer)
    current += 1
    await state.update_data(current=current, answers=answers)

    await message.answer(f"💬 <b>Фидбек</b>\n\n{feedback}")

    if current < len(questions):
        await _ask_question(message, questions, current, total=len(questions))
    else:
        await _finish_checkin(message, user, session, state, answers)


@router.callback_query(F.data.startswith("checkin:skip:"), DailyCheckin.answering)
async def cb_checkin_skip(call: CallbackQuery, user: User, session: AsyncSession, state: FSMContext) -> None:
    await call.answer("Вопрос пропущен")
    data = await state.get_data()
    questions: list = data["questions"]
    current: int = data["current"]
    answers: list = data.get("answers", [])

    answers.append("(skipped)")
    current += 1
    await state.update_data(current=current, answers=answers)

    if current < len(questions):
        await _ask_question(call.message, questions, current, total=len(questions))
    else:
        await _finish_checkin(call.message, user, session, state, answers)


async def _finish_checkin(
    message: Message,
    user: User,
    session: AsyncSession,
    state: FSMContext,
    answers: list,
) -> None:
    await state.clear()

    today = date.today()
    yesterday = date.fromordinal(today.toordinal() - 1)

    if user.checkin_last_date == yesterday:
        user.checkin_streak += 1
    elif user.checkin_last_date != today:
        user.checkin_streak = 1

    user.checkin_last_date = today

    level_up = await award_xp(session, user, "checkin_complete")
    await session.commit()

    streak = user.checkin_streak
    streak_line = ""
    if streak > 1:
        days = f"{streak} {'день' if streak == 1 else 'дня' if 2 <= streak <= 4 else 'дней'}"
        streak_line = f"\n🔥 Check-in стрик: <b>{days}</b>"

    answered = sum(1 for a in answers if a != "(skipped)")
    await message.answer(
        f"🎉 <b>Check-in выполнен!</b>\n\n"
        f"Ответов: <b>{answered}/{len(answers)}</b>{streak_line}\n\n"
        f"<b>+{XP_REWARDS['checkin_complete']} XP</b> — увидимся завтра! 💪"
    )
    if level_up:
        await message.answer(f"🎉 <b>Новый уровень {level_up}!</b>")
