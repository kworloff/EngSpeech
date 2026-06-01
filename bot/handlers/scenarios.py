from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message
from sqlalchemy.ext.asyncio import AsyncSession

from bot.handlers.chat import _last_bot_msg, _reset_context
from bot.keyboards.main_kb import chat_actions
from bot.states.onboarding import Scenario
from db.models import SubscriptionPlan, User
from services import context_store
from services.ai_service import SCENARIOS, custom_scenario_start, scenario_start
from services.xp_service import award_xp

router = Router()


def _scenarios_kb() -> InlineKeyboardMarkup:
    rows = []
    for sc_id, sc in SCENARIOS.items():
        rows.append([
            InlineKeyboardButton(
                text=f"{sc['emoji']} {sc['name']} — {sc['desc']}",
                callback_data=f"scenario:start:{sc_id}",
            )
        ])
    rows.append([
        InlineKeyboardButton(text="✏️ Своя тема", callback_data="scenario:custom", style="primary"),
    ])
    rows.append([InlineKeyboardButton(text="← Назад", callback_data="scenario:back")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


@router.message(F.text == "🎭 Сценарии")
async def menu_scenarios(message: Message, user: User) -> None:
    await message.answer(
        "🎭 <b>Ролевые сценарии</b>\n\n"
        "Выбери ситуацию — я войду в роль и мы проведём реальный диалог на английском.\n"
        "Обратная связь и XP работают как в обычном чате.\n\n"
        "Чтобы выйти из сценария — нажми <b>🆕 Новый диалог</b>.",
        reply_markup=_scenarios_kb(),
    )


@router.callback_query(F.data == "scenario:back")
async def cb_scenario_back(call: CallbackQuery) -> None:
    try:
        await call.message.delete()
    except TelegramBadRequest:
        pass
    await call.answer()


@router.callback_query(F.data == "scenario:custom")
async def cb_scenario_custom(call: CallbackQuery, state: FSMContext) -> None:
    await call.answer()
    await state.set_state(Scenario.waiting_custom_topic)
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except TelegramBadRequest:
        pass
    await call.message.answer(
        "✏️ <b>Своя тема</b>\n\n"
        "Опиши ситуацию или тему на русском или английском.\n\n"
        "<i>Примеры:</i>\n"
        "• Собеседование в пекарню\n"
        "• Врач на приёме\n"
        "• Разговор о любимых сериалах\n"
        "• Покупка машины у дилера\n"
        "• Дискуссия про искусственный интеллект\n\n"
        "Напиши — и я начну сценарий:"
    )


@router.message(StateFilter(Scenario.waiting_custom_topic), F.text & ~F.text.startswith("/"))
async def handle_custom_topic(
    message: Message,
    user: User,
    session: AsyncSession,
    state: FSMContext,
) -> None:
    topic = message.text.strip()
    await state.clear()

    await _reset_context(user.id)
    await context_store.set_scenario(user.id, "custom", custom_topic=topic)

    await message.bot.send_chat_action(message.chat.id, "typing")

    use_pro = user.subscription in (SubscriptionPlan.PRO, SubscriptionPlan.PREMIUM)
    try:
        opening = await custom_scenario_start(topic, level=user.level, use_pro=use_pro)
    except Exception:
        await message.answer("Не удалось запустить сценарий. Попробуй ещё раз.")
        return

    context = [{"role": "assistant", "content": opening}]
    await context_store.set_context(user.id, context)

    level_up = await award_xp(session, user, "topic_start")
    await session.commit()

    header = f"🎭 <b>Сценарий: {topic}</b>\n\n"
    try:
        sent = await message.answer(header + opening, reply_markup=chat_actions())
    except Exception:
        sent = await message.answer(header + opening, parse_mode=None, reply_markup=chat_actions())
    _last_bot_msg[user.id] = sent.message_id

    if level_up:
        await message.answer(f"🎉 <b>Новый уровень {level_up}!</b>\n\nПодтверди тестом: /resetlevel")


@router.callback_query(F.data.startswith("scenario:start:"))
async def cb_scenario_start(
    call: CallbackQuery,
    user: User,
    session: AsyncSession,
    state: FSMContext,
) -> None:
    sc_id = call.data.split(":", 2)[2]
    if sc_id not in SCENARIOS:
        await call.answer("Неизвестный сценарий.", show_alert=True)
        return

    sc = SCENARIOS[sc_id]
    await call.answer()
    await state.clear()

    await _reset_context(user.id)
    await context_store.set_scenario(user.id, sc_id)

    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except TelegramBadRequest:
        pass

    await call.message.bot.send_chat_action(call.message.chat.id, "typing")

    use_pro = user.subscription in (SubscriptionPlan.PRO, SubscriptionPlan.PREMIUM)
    try:
        opening = await scenario_start(sc_id, level=user.level, use_pro=use_pro)
    except Exception:
        await call.message.answer("Не удалось запустить сценарий. Попробуй ещё раз.")
        return

    context = [{"role": "assistant", "content": opening}]
    await context_store.set_context(user.id, context)

    level_up = await award_xp(session, user, "topic_start")
    await session.commit()

    header = (
        f"🎭 <b>Сценарий: {sc['emoji']} {sc['name']}</b>\n"
        f"<i>{sc['desc']}</i>\n\n"
    )
    try:
        sent = await call.message.answer(header + opening, reply_markup=chat_actions())
    except Exception:
        sent = await call.message.answer(header + opening, parse_mode=None, reply_markup=chat_actions())
    _last_bot_msg[user.id] = sent.message_id

    if level_up:
        await call.message.answer(
            f"🎉 <b>Новый уровень {level_up}!</b>\n\nПодтверди тестом: /resetlevel"
        )
