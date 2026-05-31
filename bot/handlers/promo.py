from aiogram import F, Router
from aiogram.filters import Command, CommandObject
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message
from sqlalchemy.ext.asyncio import AsyncSession

from db.models import User
from services.promo_service import PromoError, activate_promo

router = Router()


class PromoStates(StatesGroup):
    waiting_code = State()


async def _activate(message: Message, user: User, session: AsyncSession, code: str) -> None:
    try:
        promo, until = await activate_promo(session, user, code)
    except PromoError as e:
        await message.answer(f"❌ {e}")
        return

    await message.answer(
        f"🎉 <b>Промокод активирован!</b>\n\n"
        f"Подписка: <b>{promo.plan}</b>\n"
        f"Добавлено дней: <b>{promo.days}</b>\n"
        f"Действует до: <b>{until.strftime('%d.%m.%Y %H:%M')}</b>"
    )


@router.message(Command("promo"))
async def cmd_promo(
    message: Message,
    command: CommandObject,
    user: User,
    session: AsyncSession,
    state: FSMContext,
) -> None:
    if command.args:
        await _activate(message, user, session, command.args.strip())
        return
    await state.set_state(PromoStates.waiting_code)
    await message.answer(
        "🎟 <b>Активация промокода</b>\n\n"
        "Введи код промокода — и получишь подписку на нужное количество дней."
    )


@router.message(PromoStates.waiting_code, F.text & ~F.text.startswith("/"))
async def handle_promo_code(
    message: Message,
    user: User,
    session: AsyncSession,
    state: FSMContext,
) -> None:
    await state.clear()
    await _activate(message, user, session, message.text)
