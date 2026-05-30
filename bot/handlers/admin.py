from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from bot.filters.admin import IsAdmin
from db.models import SubscriptionPlan, User
from db.session import async_session_maker

router = Router()
router.message.filter(IsAdmin())
router.callback_query.filter(IsAdmin())


class AdminStates(StatesGroup):
    waiting_user_id = State()
    waiting_broadcast = State()
    waiting_plan_user_id = State()
    waiting_plan_value = State()


def main_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📊 Статистика", callback_data="adm:stats", style="primary")],
        [InlineKeyboardButton(text="👤 Найти пользователя", callback_data="adm:find_user")],
        [InlineKeyboardButton(text="💎 Изменить подписку", callback_data="adm:set_plan", style="primary")],
        [InlineKeyboardButton(text="📢 Рассылка", callback_data="adm:broadcast", style="success")],
    ])


def back_btn() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="← Назад", callback_data="adm:menu")]
    ])


@router.message(Command("admin"))
async def cmd_admin(message: Message) -> None:
    await message.answer("🔧 <b>Админ-панель EngSpeech</b>", reply_markup=main_menu())


# ── Menu ──────────────────────────────────────────────────────────────────────

@router.callback_query(F.data == "adm:menu")
async def back_to_menu(call: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await call.message.edit_text("🔧 <b>Админ-панель EngSpeech</b>", reply_markup=main_menu())


# ── Stats ─────────────────────────────────────────────────────────────────────

@router.callback_query(F.data == "adm:stats")
async def show_stats(call: CallbackQuery) -> None:
    async with async_session_maker() as session:
        total = await session.scalar(select(func.count()).select_from(User))

        paid_plans = (SubscriptionPlan.BASIC, SubscriptionPlan.PRO, SubscriptionPlan.PREMIUM)
        paid = await session.scalar(
            select(func.count()).select_from(User).where(User.subscription.in_(paid_plans))
        )

        basic = await session.scalar(
            select(func.count()).select_from(User).where(User.subscription == SubscriptionPlan.BASIC)
        )
        pro = await session.scalar(
            select(func.count()).select_from(User).where(User.subscription == SubscriptionPlan.PRO)
        )
        premium = await session.scalar(
            select(func.count()).select_from(User).where(User.subscription == SubscriptionPlan.PREMIUM)
        )

    text = (
        "📊 <b>Статистика</b>\n\n"
        f"👥 Всего пользователей: <b>{total}</b>\n"
        f"💎 Платящих: <b>{paid}</b>\n\n"
        f"  Basic: {basic}\n"
        f"  Pro:   {pro}\n"
        f"  Premium: {premium}\n"
    )
    await call.message.edit_text(text, reply_markup=back_btn())


# ── Find user ─────────────────────────────────────────────────────────────────

@router.callback_query(F.data == "adm:find_user")
async def find_user_prompt(call: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(AdminStates.waiting_user_id)
    await call.message.edit_text("Введи Telegram ID пользователя:", reply_markup=back_btn())


@router.message(AdminStates.waiting_user_id)
async def find_user_result(message: Message, state: FSMContext) -> None:
    await state.clear()
    if not message.text.strip().lstrip("-").isdigit():
        await message.answer("Неверный формат. Введи числовой Telegram ID.", reply_markup=back_btn())
        return

    user_id = int(message.text.strip())
    async with async_session_maker() as session:
        user = await session.get(User, user_id)

    if user is None:
        await message.answer("❌ Пользователь не найден.", reply_markup=back_btn())
        return

    text = (
        f"👤 <b>Пользователь</b>\n\n"
        f"ID: <code>{user.id}</code>\n"
        f"Имя: {user.first_name}\n"
        f"Username: @{user.username or '—'}\n"
        f"Уровень: {user.level}\n"
        f"XP: {user.xp}\n"
        f"Подписка: <b>{user.subscription}</b>\n"
        f"Токены: {user.tokens}\n"
        f"Стрик: {user.streak} дней\n"
        f"Сообщений сегодня: {user.messages_today}\n"
        f"Зарегистрирован: {user.created_at.strftime('%d.%m.%Y')}"
    )
    await message.answer(text, reply_markup=back_btn())


# ── Set plan ──────────────────────────────────────────────────────────────────

@router.callback_query(F.data == "adm:set_plan")
async def set_plan_prompt_user(call: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(AdminStates.waiting_plan_user_id)
    await call.message.edit_text("Введи Telegram ID пользователя:", reply_markup=back_btn())


@router.message(AdminStates.waiting_plan_user_id)
async def set_plan_prompt_plan(message: Message, state: FSMContext) -> None:
    if not message.text.strip().lstrip("-").isdigit():
        await message.answer("Неверный формат.", reply_markup=back_btn())
        await state.clear()
        return

    await state.update_data(plan_user_id=int(message.text.strip()))
    await state.set_state(AdminStates.waiting_plan_value)

    plans_kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🆓 Free", callback_data="adm:plan:free", style="danger")],
        [InlineKeyboardButton(text="⭐ Basic", callback_data="adm:plan:basic")],
        [InlineKeyboardButton(text="🚀 Pro", callback_data="adm:plan:pro", style="primary")],
        [InlineKeyboardButton(text="💎 Premium", callback_data="adm:plan:premium", style="success")],
        [InlineKeyboardButton(text="← Назад", callback_data="adm:menu")],
    ])
    await message.answer("Выбери план:", reply_markup=plans_kb)


@router.callback_query(F.data.startswith("adm:plan:"), AdminStates.waiting_plan_value)
async def set_plan_apply(call: CallbackQuery, state: FSMContext) -> None:
    plan = call.data.split(":")[2]
    data = await state.get_data()
    user_id = data["plan_user_id"]
    await state.clear()

    async with async_session_maker() as session:
        user = await session.get(User, user_id)
        if user is None:
            await call.message.edit_text("❌ Пользователь не найден.", reply_markup=back_btn())
            return
        user.subscription = plan
        await session.commit()

    await call.message.edit_text(
        f"✅ Подписка пользователя <code>{user_id}</code> изменена на <b>{plan}</b>.",
        reply_markup=back_btn(),
    )


# ── Broadcast ─────────────────────────────────────────────────────────────────

@router.callback_query(F.data == "adm:broadcast")
async def broadcast_prompt(call: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(AdminStates.waiting_broadcast)
    await call.message.edit_text(
        "Введи текст рассылки (HTML поддерживается).\nОтправь /cancel для отмены.",
        reply_markup=back_btn(),
    )


@router.message(AdminStates.waiting_broadcast)
async def broadcast_send(message: Message, state: FSMContext) -> None:
    if message.text and message.text.strip() == "/cancel":
        await state.clear()
        await message.answer("Рассылка отменена.", reply_markup=main_menu())
        return

    await state.clear()
    text = message.text or message.caption or ""

    async with async_session_maker() as session:
        result = await session.execute(select(User.id))
        user_ids = [row[0] for row in result.fetchall()]

    sent, failed = 0, 0
    for uid in user_ids:
        try:
            await message.bot.send_message(uid, text)
            sent += 1
        except Exception:
            failed += 1

    await message.answer(
        f"📢 Рассылка завершена.\n✅ Доставлено: {sent}\n❌ Ошибок: {failed}",
        reply_markup=main_menu(),
    )
