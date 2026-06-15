import secrets

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
    WebAppInfo,
)
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from datetime import datetime, timedelta, timezone

from bot.middlewares.maintenance_middleware import MAINTENANCE_KEY, is_maintenance
from services.context_store import _r
from services.scheduler import REVIEW_NOTIFY_KEY

from core.config import settings
from bot.filters.admin import IsAdmin
from db.models import FunnelEvent, Promocode, SubscriptionPlan, User
from db.session import async_session_maker
from services.ai_service import get_openai_balance, get_openrouter_balance
from services.token_service import add_tokens
from services.promo_service import (
    PromoError,
    create_promo,
    deactivate_promo,
    get_promo_activations,
    list_promos,
)

router = Router()
router.message.filter(IsAdmin())
router.callback_query.filter(IsAdmin())


class AdminStates(StatesGroup):
    waiting_user_id = State()
    waiting_broadcast = State()
    waiting_plan_user_id = State()
    waiting_plan_value = State()
    promo_code = State()
    promo_plan = State()
    promo_days = State()
    promo_max = State()
    promo_valid = State()
    gift_user_id = State()
    gift_amount = State()


def main_menu(review_notify_on: bool = True) -> InlineKeyboardMarkup:
    notify_label = "🔔 Уведомления об отзывах: ВКЛ" if review_notify_on else "🔕 Уведомления об отзывах: ВЫКЛ"
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📊 Статистика", callback_data="adm:stats", style="primary")],
        [InlineKeyboardButton(text="👤 Найти пользователя", callback_data="adm:find_user")],
        [InlineKeyboardButton(text="💎 Изменить подписку", callback_data="adm:set_plan", style="primary")],
        [InlineKeyboardButton(text="🎁 Начислить токены / дни", callback_data="adm:gift_menu", style="success")],
        [InlineKeyboardButton(text="🎟 Промокоды", callback_data="adm:promo_menu")],
        [InlineKeyboardButton(text="📢 Рассылка", callback_data="adm:broadcast")],
        [InlineKeyboardButton(text="📣 Анонс Mini App + языки", callback_data="adm:announce_miniapp", style="primary")],
        [InlineKeyboardButton(text="💰 Баланс OpenRouter", callback_data="adm:billing")],
        [InlineKeyboardButton(text="🤖 Баланс OpenAI", callback_data="adm:billing_openai")],
        [InlineKeyboardButton(text=notify_label, callback_data="adm:toggle_review_notify")],
    ])


def promo_menu_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="➕ Создать промокод", callback_data="adm:promo_new", style="success")],
        [InlineKeyboardButton(text="📋 Активные", callback_data="adm:promo_list:0")],
        [InlineKeyboardButton(text="🗄 Архив", callback_data="adm:promo_list:1")],
        [InlineKeyboardButton(text="← Назад", callback_data="adm:menu")],
    ])


def promo_back_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="← К промокодам", callback_data="adm:promo_menu")]
    ])


def back_btn() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="← Назад", callback_data="adm:menu")]
    ])


async def _review_notify_on() -> bool:
    val = await _r().get(REVIEW_NOTIFY_KEY)
    return val != "0"


@router.message(Command("admin"))
async def cmd_admin(message: Message) -> None:
    on = await _review_notify_on()
    await message.answer("🔧 <b>Админ-панель EngSpeech</b>", reply_markup=main_menu(on))


# ── Menu ──────────────────────────────────────────────────────────────────────

@router.callback_query(F.data == "adm:menu")
async def back_to_menu(call: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    on = await _review_notify_on()
    await call.message.edit_text("🔧 <b>Админ-панель EngSpeech</b>", reply_markup=main_menu(on))


@router.callback_query(F.data == "adm:toggle_review_notify")
async def toggle_review_notify(call: CallbackQuery) -> None:
    await call.answer()
    on = await _review_notify_on()
    new_val = "0" if on else "1"
    await _r().set(REVIEW_NOTIFY_KEY, new_val)
    new_on = new_val == "1"
    status = "включены ✅" if new_on else "отключены 🔕"
    try:
        await call.message.edit_text(
            f"🔧 <b>Админ-панель EngSpeech</b>\n\n<i>Уведомления об отзывах {status}</i>",
            reply_markup=main_menu(new_on),
        )
    except Exception:
        pass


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


# ── Billing ───────────────────────────────────────────────────────────────────

@router.callback_query(F.data == "adm:billing")
async def show_billing(call: CallbackQuery) -> None:
    try:
        balance = await get_openrouter_balance()
        remaining = balance["remaining"]
        threshold = settings.BILLING_ALERT_THRESHOLD
        status = "✅ OK" if remaining >= threshold else f"⚠️ Ниже порога (${threshold:.2f})"
        text = (
            f"💰 <b>OpenRouter — баланс</b>\n\n"
            f"Остаток: <b>${remaining:.2f}</b>\n"
            f"Использовано: ${balance['usage']:.2f}\n"
            f"Куплено: ${balance['credits']:.2f}\n\n"
            f"Статус: {status}"
        )
    except Exception as e:
        text = f"❌ Не удалось получить баланс:\n<code>{e}</code>"
    await call.message.edit_text(text, reply_markup=back_btn())


@router.callback_query(F.data == "adm:billing_openai")
async def show_billing_openai(call: CallbackQuery) -> None:
    try:
        data = await get_openai_balance()
        balance = data["balance"]
        currency = data["currency"]
        status = "✅ OK" if balance > 1.0 else "⚠️ Низкий баланс!"
        text = (
            f"🤖 <b>OpenAI — баланс</b>\n\n"
            f"Остаток: <b>${balance:.2f} {currency}</b>\n\n"
            f"Статус: {status}\n"
            f"<i>Используется для: Whisper pronunciation (7.1)</i>"
        )
    except ValueError:
        text = "⚠️ <b>OpenAI API ключ не задан</b>\n\nДобавь <code>OPENAI_API_KEY</code> в .env на сервере."
    except Exception as e:
        text = f"❌ Не удалось получить баланс:\n<code>{e}</code>"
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


# ── Mini App announcement ──────────────────────────────────────────────────────

MINIAPP_URL = "https://engspeech.fun"

ANNOUNCE_TEXTS: dict[str, str] = {
    "ru": (
        "🎉 <b>Большое обновление EngSpeech!</b>\n\n"
        "📱 <b>Мини-приложение</b>\n"
        "Теперь у нас есть полноценное приложение прямо в Telegram. Словарь со свайпами, курсы, ежедневные задания, AI-чат, 5 мини-игр и инструменты — всё в одном месте.\n\n"
        "🌍 <b>Твой родной язык</b>\n"
        "Переводы, объяснения ошибок и подсказки теперь на твоём языке. Выбери его в настройках приложения.\n\n"
        "🎮 <b>5 мини-игр для прокачки:</b>\n"
        "💣 Минное поле · 👮 Граммар-патруль · 🪞 Перевёртыш · 🧟 Франкенштейн · 🕵️ Контрабанда\n\n"
        "<i>Открой приложение и учи английский по-новому!</i>"
    ),
    "uk": (
        "🎉 <b>Велике оновлення EngSpeech!</b>\n\n"
        "📱 <b>Міні-застосунок</b>\n"
        "Тепер є повноцінний застосунок прямо в Telegram. Словник зі свайпами, курси, завдання, AI-чат, 5 ігор та інструменти — все в одному місці.\n\n"
        "🌍 <b>Твоя рідна мова</b>\n"
        "Переклади, пояснення помилок і підказки тепер твоєю мовою. Вибери у налаштуваннях застосунку.\n\n"
        "🎮 <b>5 міні-ігор для прокачки:</b>\n"
        "💣 Мінне поле · 👮 Граммар-патруль · 🪞 Перевертень · 🧟 Франкенштейн · 🕵️ Контрабанда\n\n"
        "<i>Відкрий застосунок і вчи англійську по-новому!</i>"
    ),
    "be": (
        "🎉 <b>Вялікае абнаўленне EngSpeech!</b>\n\n"
        "📱 <b>Міні-прыкладанне</b>\n"
        "Цяпер ёсць паўнавартаснае прыкладанне прама ў Telegram. Слоўнік са свайпамі, курсы, заданні, AI-чат, 5 гульняў і інструменты — усё ў адным месцы.\n\n"
        "🌍 <b>Твая родная мова</b>\n"
        "Пераклады, тлумачэнні памылак і падказкі цяпер на тваёй мове. Выбяры ў наладах прыкладання.\n\n"
        "🎮 <b>5 міні-гульняў для прапрацоўкі:</b>\n"
        "💣 Мінавае поле · 👮 Граммар-патруль · 🪞 Перавертыш · 🧟 Франкенштэйн · 🕵️ Кантрабанда\n\n"
        "<i>Адкрый прыкладанне і вучы ангельскую па-новаму!</i>"
    ),
    "kk": (
        "🎉 <b>EngSpeech үлкен жаңартуы!</b>\n\n"
        "📱 <b>Мини-қосымша</b>\n"
        "Енді Telegram ішінде толыққанды қосымша бар. Свайпты сөздік, курстар, тапсырмалар, AI-чат, 5 ойын және құралдар — бір жерде.\n\n"
        "🌍 <b>Туған тілің</b>\n"
        "Аудармалар, қате түсіндірмелері және кеңестер енді туған тіліңде. Қосымша параметрлерінде таңда.\n\n"
        "🎮 <b>Дағдыларды дамытуға 5 мини-ойын:</b>\n"
        "💣 Миналы өріс · 👮 Грамматика патрулі · 🪞 Аудармашы · 🧟 Франкенштейн · 🕵️ Контрабанда\n\n"
        "<i>Қосымшаны ашып, ағылшынды жаңаша үйрен!</i>"
    ),
    "ro": (
        "🎉 <b>Actualizare mare EngSpeech!</b>\n\n"
        "📱 <b>Mini-aplicație</b>\n"
        "Acum avem o aplicație completă direct în Telegram. Vocabular cu swipe, cursuri, sarcini zilnice, chat AI, 5 jocuri și instrumente — totul într-un singur loc.\n\n"
        "🌍 <b>Limba ta natală</b>\n"
        "Traducerile, explicațiile erorilor și indiciile sunt acum în limba ta. Alege în setările aplicației.\n\n"
        "🎮 <b>5 mini-jocuri pentru antrenament:</b>\n"
        "💣 Câmpul minat · 👮 Patrula gramaticală · 🪞 Răsturnătorul · 🧟 Frankenstein · 🕵️ Contrabandă\n\n"
        "<i>Deschide aplicația și învață engleza într-un mod nou!</i>"
    ),
    "uz": (
        "🎉 <b>EngSpeech katta yangilanishi!</b>\n\n"
        "📱 <b>Mini-ilova</b>\n"
        "Endi Telegram ichida to'liq ilova mavjud. Swipe lug'at, kurslar, kunlik vazifalar, AI-chat, 5 o'yin va vositalar — hammasi bir joyda.\n\n"
        "🌍 <b>Ona tiling</b>\n"
        "Tarjimalar, xato tushuntirishlari va maslahatlar endi ona tilingda. Ilova sozlamalarida tanlang.\n\n"
        "🎮 <b>Ko'nikmalarni rivojlantirish uchun 5 mini-o'yin:</b>\n"
        "💣 Minali dala · 👮 Grammatika patrul · 🪞 Ag'dargich · 🧟 Frankenshteyn · 🕵️ Kontrabanda\n\n"
        "<i>Ilovani oching va ingliz tilini yangicha o'rganing!</i>"
    ),
}

ANNOUNCE_BTN_LABELS: dict[str, str] = {
    "ru": "📱 Открыть EngSpeech",
    "uk": "📱 Відкрити EngSpeech",
    "be": "📱 Адкрыць EngSpeech",
    "kk": "📱 EngSpeech ашу",
    "ro": "📱 Deschide EngSpeech",
    "uz": "📱 EngSpeech ochish",
}


def _announce_kb(lang: str = "ru") -> InlineKeyboardMarkup:
    label = ANNOUNCE_BTN_LABELS.get(lang, ANNOUNCE_BTN_LABELS["ru"])
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=label, web_app=WebAppInfo(url=MINIAPP_URL))]
    ])


@router.callback_query(F.data == "adm:announce_miniapp")
async def announce_miniapp_preview(call: CallbackQuery) -> None:
    await call.answer()
    preview = ANNOUNCE_TEXTS["ru"]
    await call.message.answer(
        f"👁 <b>Превью оповещения (RU):</b>\n\n{preview}",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="📱 Открыть EngSpeech", web_app=WebAppInfo(url=MINIAPP_URL))],
        ]),
    )
    await call.message.answer(
        "☝️ Так будет выглядеть у пользователей (на языке каждого).\n\n"
        "Готово к отправке?",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="✅ Отправить всем", callback_data="adm:announce_miniapp:send", style="success")],
            [InlineKeyboardButton(text="← Отмена", callback_data="adm:menu")],
        ]),
    )


@router.callback_query(F.data == "adm:announce_miniapp:send")
async def announce_miniapp_send(call: CallbackQuery) -> None:
    await call.answer("Отправляю…")
    await call.message.edit_text("⏳ Рассылка запущена, подожди…")

    async with async_session_maker() as session:
        result = await session.execute(select(User.id, User.native_lang))
        users = result.fetchall()

    sent = failed = 0
    for uid, native_lang in users:
        lang = native_lang or "ru"
        text = ANNOUNCE_TEXTS.get(lang, ANNOUNCE_TEXTS["ru"])
        kb = _announce_kb(lang)
        try:
            await call.bot.send_message(uid, text, reply_markup=kb)
            sent += 1
        except Exception:
            failed += 1

    await call.message.edit_text(
        f"📣 <b>Анонс отправлен!</b>\n\n"
        f"✅ Доставлено: {sent}\n❌ Ошибок: {failed}",
        reply_markup=back_btn(),
    )


# ── Promocodes ────────────────────────────────────────────────────────────────

@router.callback_query(F.data == "adm:promo_menu")
async def promo_menu(call: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await call.message.edit_text(
        "🎟 <b>Промокоды</b>\n\n"
        "Создавай промокоды, просматривай статистику и архив.",
        reply_markup=promo_menu_kb(),
    )


# Create flow
@router.callback_query(F.data == "adm:promo_new")
async def promo_new_start(call: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(AdminStates.promo_code)
    await call.message.edit_text(
        "1️⃣ <b>Код промокода</b>\n\n"
        "Введи код (3–32 символа, буквы/цифры/_/-).\n"
        "Например: <code>WELCOME10</code>",
        reply_markup=promo_back_kb(),
    )


@router.message(AdminStates.promo_code)
async def promo_set_code(message: Message, state: FSMContext) -> None:
    await state.update_data(code=message.text.strip())
    await state.set_state(AdminStates.promo_plan)
    plans_kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="⭐ Basic", callback_data="adm:promo_p:basic")],
        [InlineKeyboardButton(text="🚀 Pro", callback_data="adm:promo_p:pro", style="primary")],
        [InlineKeyboardButton(text="💎 Premium", callback_data="adm:promo_p:premium", style="success")],
        [InlineKeyboardButton(text="← К промокодам", callback_data="adm:promo_menu")],
    ])
    await message.answer("2️⃣ <b>План подписки</b>", reply_markup=plans_kb)


@router.callback_query(F.data.startswith("adm:promo_p:"), AdminStates.promo_plan)
async def promo_set_plan(call: CallbackQuery, state: FSMContext) -> None:
    plan = call.data.split(":")[2]
    await state.update_data(plan=plan)
    await state.set_state(AdminStates.promo_days)
    await call.message.edit_text(
        f"План: <b>{plan}</b>\n\n"
        "3️⃣ <b>Количество дней подписки</b>\n\n"
        "На сколько дней даётся подписка при активации? Введи число.",
        reply_markup=promo_back_kb(),
    )


@router.message(AdminStates.promo_days)
async def promo_set_days(message: Message, state: FSMContext) -> None:
    if not message.text.strip().isdigit() or int(message.text.strip()) <= 0:
        await message.answer("Введи положительное число.", reply_markup=promo_back_kb())
        return
    await state.update_data(days=int(message.text.strip()))
    await state.set_state(AdminStates.promo_max)
    await message.answer(
        "4️⃣ <b>Максимум активаций</b>\n\n"
        "Сколько раз можно активировать промокод? Введи число.",
        reply_markup=promo_back_kb(),
    )


@router.message(AdminStates.promo_max)
async def promo_set_max(message: Message, state: FSMContext) -> None:
    if not message.text.strip().isdigit() or int(message.text.strip()) <= 0:
        await message.answer("Введи положительное число.", reply_markup=promo_back_kb())
        return
    await state.update_data(max_activations=int(message.text.strip()))
    await state.set_state(AdminStates.promo_valid)
    await message.answer(
        "5️⃣ <b>Срок действия промокода</b>\n\n"
        "Сколько дней промокод будет действовать (дедлайн)? Введи число.",
        reply_markup=promo_back_kb(),
    )


@router.message(AdminStates.promo_valid)
async def promo_create_finish(message: Message, state: FSMContext) -> None:
    if not message.text.strip().isdigit() or int(message.text.strip()) <= 0:
        await message.answer("Введи положительное число.", reply_markup=promo_back_kb())
        return
    data = await state.get_data()
    await state.clear()
    valid_days = int(message.text.strip())

    try:
        async with async_session_maker() as session:
            promo = await create_promo(
                session=session,
                code=data["code"],
                plan=data["plan"],
                days=data["days"],
                max_activations=data["max_activations"],
                valid_days=valid_days,
                admin_id=message.from_user.id,
            )
    except PromoError as e:
        await message.answer(f"❌ {e}", reply_markup=promo_back_kb())
        return

    await message.answer(
        f"✅ <b>Промокод создан</b>\n\n"
        f"Код: <code>{promo.code}</code>\n"
        f"План: <b>{promo.plan}</b>\n"
        f"Дней подписки: <b>{promo.days}</b>\n"
        f"Активаций: <b>0/{promo.max_activations}</b>\n"
        f"Действует до: <b>{promo.expires_at.strftime('%d.%m.%Y %H:%M')}</b>\n\n"
        f"Поделись с пользователями: <code>/promo {promo.code}</code>",
        reply_markup=promo_back_kb(),
    )


# List active/archive
@router.callback_query(F.data.startswith("adm:promo_list:"))
async def promo_list(call: CallbackQuery) -> None:
    archive = call.data.split(":")[2] == "1"
    async with async_session_maker() as session:
        promos = await list_promos(session, archive=archive)

    title = "🗄 <b>Архив промокодов</b>" if archive else "📋 <b>Активные промокоды</b>"
    if not promos:
        await call.message.edit_text(
            f"{title}\n\nСписок пуст.",
            reply_markup=promo_back_kb(),
        )
        return

    now = datetime.now(timezone.utc)
    buttons = []
    lines = [title, ""]
    for p in promos:
        expires_at = p.expires_at if p.expires_at.tzinfo else p.expires_at.replace(tzinfo=timezone.utc)
        if archive:
            if not p.is_active:
                status = "🚫 отключён"
            elif now > expires_at:
                status = "⏱ истёк"
            else:
                status = "✋ исчерпан"
        else:
            days_left = (expires_at - now).days
            status = f"⏳ {days_left}д"
        lines.append(
            f"<code>{p.code}</code> · {p.plan} · {p.days}д · "
            f"{p.activations_count}/{p.max_activations} · {status}"
        )
        buttons.append([InlineKeyboardButton(
            text=f"🔍 {p.code}",
            callback_data=f"adm:promo_view:{p.id}",
        )])
    buttons.append([InlineKeyboardButton(text="← К промокодам", callback_data="adm:promo_menu")])

    await call.message.edit_text("\n".join(lines), reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons))


# Detail view
@router.callback_query(F.data.startswith("adm:promo_view:"))
async def promo_view(call: CallbackQuery) -> None:
    promo_id = int(call.data.split(":")[2])
    async with async_session_maker() as session:
        promo = await session.get(Promocode, promo_id)
        if not promo:
            await call.message.edit_text("Промокод не найден.", reply_markup=promo_back_kb())
            return
        activations = await get_promo_activations(session, promo_id)

    now = datetime.now(timezone.utc)
    expires_at = promo.expires_at if promo.expires_at.tzinfo else promo.expires_at.replace(tzinfo=timezone.utc)
    is_expired = now > expires_at
    is_exhausted = promo.activations_count >= promo.max_activations

    if not promo.is_active:
        status = "🚫 Отключён"
    elif is_expired:
        status = "⏱ Срок истёк"
    elif is_exhausted:
        status = "✋ Все активации использованы"
    else:
        status = f"✅ Активен ({(expires_at - now).days} дн. осталось)"

    lines = [
        f"🎟 <b>Промокод {promo.code}</b>",
        "",
        f"Статус: <b>{status}</b>",
        f"План: <b>{promo.plan}</b>",
        f"Дней подписки: <b>{promo.days}</b>",
        f"Активаций: <b>{promo.activations_count}/{promo.max_activations}</b>",
        f"Действует до: <b>{expires_at.strftime('%d.%m.%Y %H:%M')}</b>",
        f"Создан: {promo.created_at.strftime('%d.%m.%Y')}",
        "",
    ]
    if activations:
        lines.append(f"<b>Активировали ({len(activations)}):</b>")
        for u, at in activations[:20]:
            uname = f"@{u.username}" if u.username else u.first_name
            lines.append(f"• {uname} · <code>{u.id}</code> · {at.strftime('%d.%m %H:%M')}")
        if len(activations) > 20:
            lines.append(f"<i>...и ещё {len(activations) - 20}</i>")
    else:
        lines.append("<i>Никто пока не активировал.</i>")

    buttons = []
    if promo.is_active and not is_expired and not is_exhausted:
        buttons.append([InlineKeyboardButton(
            text="🚫 Отключить",
            callback_data=f"adm:promo_off:{promo.id}",
            style="danger",
        )])
    buttons.append([InlineKeyboardButton(text="← Назад", callback_data="adm:promo_menu")])

    await call.message.edit_text("\n".join(lines), reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons))


# ── Gift tokens / subscription days ──────────────────────────────────────────

def _gift_type_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🪙 Токены", callback_data="adm:gift_type:tokens", style="primary")],
        [InlineKeyboardButton(text="📅 Дни подписки", callback_data="adm:gift_type:days", style="success")],
        [InlineKeyboardButton(text="← Назад", callback_data="adm:menu")],
    ])


@router.callback_query(F.data == "adm:gift_menu")
async def gift_menu(call: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(AdminStates.gift_user_id)
    await call.message.edit_text(
        "🎁 <b>Начислить токены или дни подписки</b>\n\n"
        "Введи Telegram ID пользователя:",
        reply_markup=back_btn(),
    )


@router.message(AdminStates.gift_user_id)
async def gift_get_user(message: Message, state: FSMContext) -> None:
    if not message.text.strip().lstrip("-").isdigit():
        await message.answer("Неверный формат. Введи числовой Telegram ID.", reply_markup=back_btn())
        return

    user_id = int(message.text.strip())
    async with async_session_maker() as session:
        user = await session.get(User, user_id)

    if user is None:
        await message.answer("❌ Пользователь не найден.", reply_markup=back_btn())
        await state.clear()
        return

    await state.update_data(gift_user_id=user_id)
    name = f"{user.first_name} (@{user.username})" if user.username else user.first_name
    await message.answer(
        f"👤 <b>{name}</b> · <code>{user_id}</code>\n"
        f"Подписка: <b>{user.subscription}</b>  · Токены: <b>{user.tokens}</b>\n\n"
        "Что начислить?",
        reply_markup=_gift_type_kb(),
    )


@router.callback_query(F.data.startswith("adm:gift_type:"), AdminStates.gift_user_id)
async def gift_choose_type(call: CallbackQuery, state: FSMContext) -> None:
    gift_type = call.data.split(":")[2]
    await state.update_data(gift_type=gift_type)
    await state.set_state(AdminStates.gift_amount)

    if gift_type == "tokens":
        prompt = "Сколько токенов начислить? Введи число:"
    else:
        prompt = "Сколько дней подписки начислить? Введи число:"

    await call.message.edit_text(prompt, reply_markup=back_btn())


@router.message(AdminStates.gift_amount)
async def gift_apply(message: Message, state: FSMContext) -> None:
    if not message.text.strip().isdigit() or int(message.text.strip()) <= 0:
        await message.answer("Введи положительное число.", reply_markup=back_btn())
        return

    amount = int(message.text.strip())
    data = await state.get_data()
    await state.clear()

    user_id = data["gift_user_id"]
    gift_type = data["gift_type"]

    async with async_session_maker() as session:
        user = await session.get(User, user_id)
        if user is None:
            await message.answer("❌ Пользователь не найден.", reply_markup=back_btn())
            return

        if gift_type == "tokens":
            await add_tokens(session, user, amount, "admin_gift")
            await session.commit()
            result_text = f"🪙 Начислено <b>{amount} токенов</b>\nБаланс: <b>{user.tokens}</b>"
            notify_text = f"🎁 Тебе начислено <b>{amount} токенов</b> от администратора!"
        else:
            now = datetime.now(timezone.utc)
            current = user.subscription_until
            if current and current.tzinfo is None:
                current = current.replace(tzinfo=timezone.utc)
            # Если подписка FREE или истекла — начинаем от сейчас
            base = current if (current and current > now) else now
            user.subscription_until = base + timedelta(days=amount)
            if user.subscription == SubscriptionPlan.FREE:
                user.subscription = SubscriptionPlan.BASIC
            await session.commit()
            until_str = user.subscription_until.strftime("%d.%m.%Y")
            result_text = f"📅 Начислено <b>{amount} дней подписки</b>\nАктивна до: <b>{until_str}</b>"
            notify_text = (
                f"🎁 Тебе начислено <b>{amount} дней подписки</b> от администратора!\n"
                f"Активна до: <b>{until_str}</b>"
            )

    await message.answer(f"✅ {result_text}", reply_markup=back_btn())

    try:
        await message.bot.send_message(user_id, notify_text)
    except Exception:
        pass


@router.callback_query(F.data.startswith("adm:promo_off:"))
async def promo_deactivate(call: CallbackQuery) -> None:
    promo_id = int(call.data.split(":")[2])
    async with async_session_maker() as session:
        await deactivate_promo(session, promo_id)
    try:
        await call.answer("Промокод отключён", show_alert=True)
    except Exception:
        pass
    # Refresh view
    call.data = f"adm:promo_view:{promo_id}"
    await promo_view(call)


# ── Funnel analytics ───────────────────────────────────────────────────────────

FUNNEL_STEPS = [
    ("start",               "1️⃣", "Запустили бота"),
    ("onboarding_complete", "2️⃣", "Прошли онбординг"),
    ("first_chat",          "3️⃣", "Первый чат"),
    ("second_chat",         "4️⃣", "Вернулись (2+ чат) 🔄"),
    ("first_lesson",        "5️⃣", "Первый урок"),
    ("paywall_seen",        "6️⃣", "Увидели пейволл"),
    ("subscription_bought", "7️⃣", "Купили подписку 💳"),
    ("tokens_bought",       "8️⃣", "Купили токены 🪙"),
]


def _bar(pct: float, width: int = 12) -> str:
    filled = round(pct / 100 * width)
    return "█" * filled + "░" * (width - filled)


@router.message(Command("funnel"))
async def cmd_funnel(message: Message, session: AsyncSession) -> None:
    total_users = (await session.execute(select(func.count(User.id)))).scalar_one()

    lines = [f"📊 <b>Воронка конверсии</b>  ·  👥 <b>{total_users}</b> польз.\n"]

    # For "second_chat" use total_messages >= 2 (events may be missing for historical users)
    returned_cnt = (await session.execute(
        select(func.count(User.id)).where(User.total_messages >= 2)
    )).scalar_one()

    prev = total_users or 1
    for event, num, label in FUNNEL_STEPS:
        if event == "second_chat":
            cnt = returned_cnt
        else:
            cnt = (await session.execute(
                select(func.count(FunnelEvent.user_id.distinct()))
                .where(FunnelEvent.event == event)
            )).scalar_one()

        pct_total = cnt / total_users * 100 if total_users else 0
        drop = 100 - (cnt / prev * 100) if prev else 0

        bar = _bar(pct_total)
        drop_str = f"  <i>↓ −{drop:.0f}%</i>" if drop > 0 and cnt < prev else ""
        lines.append(
            f"{num} <b>{label}</b>\n"
            f"   <code>{bar}</code>  {pct_total:.0f}%  ·  {cnt} чел.{drop_str}"
        )
        prev = cnt or 1

    # Retention stats from total_messages (covers all historical users)
    first_chat_cnt = (await session.execute(
        select(func.count(FunnelEvent.user_id.distinct()))
        .where(FunnelEvent.event == "first_chat")
    )).scalar_one() or 1

    returned = (await session.execute(
        select(func.count(User.id)).where(User.total_messages >= 2)
    )).scalar_one()

    engaged = (await session.execute(
        select(func.count(User.id)).where(User.total_messages >= 10)
    )).scalar_one()

    retention_pct = round(returned / first_chat_cnt * 100)
    retention_block = (
        "🔄 <b>Retention</b>\n"
        f"   2+ сообщ: <b>{returned}</b>  ({retention_pct}% от чатящихся)\n"
        f"   10+ сообщ: <b>{engaged}</b>"
    )

    # New users footer — compact, single newlines
    now = datetime.now(timezone.utc)
    footer = ["📅 <b>Новые пользователи</b>"]
    for days, label in ((1, "Сегодня"), (7, "За 7 дней"), (30, "За 30 дней")):
        since = now - timedelta(days=days)
        cnt = (await session.execute(
            select(func.count(User.id)).where(User.created_at >= since)
        )).scalar_one()
        footer.append(f"   {label}: <b>{cnt}</b>")

    await message.answer("\n\n".join(lines) + "\n\n" + retention_block + "\n\n" + "\n".join(footer))


# ── Maintenance mode ──────────────────────────────────────────────────────────

@router.message(Command("maintenance"), IsAdmin())
async def cmd_maintenance(message: Message) -> None:
    if await is_maintenance():
        await message.answer(
            "⚠️ Бот уже в режиме обслуживания.\n"
            "Используй /maintenance_off чтобы вернуть в работу."
        )
        return

    # Записываем timestamp начала в Redis
    started_at = datetime.now(timezone.utc).timestamp()
    await _r().set(MAINTENANCE_KEY, str(started_at))

    # Рассылка всем пользователям
    async with async_session_maker() as session:
        result = await session.execute(select(User.id))
        user_ids = [row[0] for row in result.fetchall()]

    sent, failed = 0, 0
    for uid in user_ids:
        if uid == message.from_user.id:
            continue
        try:
            await message.bot.send_message(
                uid,
                "🔧 <b>Бот на техническом обслуживании</b>\n\n"
                "Мы проводим обновление — скоро всё будет готово!\n\n"
                "⏸ Время твоей подписки <b>заморожено</b> и не сгорает пока бот недоступен.\n"
                "Мы уведомим тебя как только всё заработает.",
            )
            sent += 1
        except Exception:
            failed += 1

    await message.answer(
        f"🔧 <b>Режим обслуживания включён</b>\n\n"
        f"📢 Уведомлено: {sent} пользователей (ошибок: {failed})\n"
        f"⏸ Подписки заморожены с {datetime.now(timezone.utc).strftime('%H:%M UTC')}\n\n"
        f"Для завершения: /maintenance_off"
    )


@router.message(Command("maintenance_off"), IsAdmin())
async def cmd_maintenance_off(message: Message) -> None:
    if not await is_maintenance():
        await message.answer("ℹ️ Бот уже работает в обычном режиме.")
        return

    # Считаем длительность простоя
    started_raw = await _r().get(MAINTENANCE_KEY)
    await _r().delete(MAINTENANCE_KEY)

    freeze_seconds = 0
    if started_raw:
        try:
            started_at = float(started_raw)
            freeze_seconds = int(datetime.now(timezone.utc).timestamp() - started_at)
        except ValueError:
            pass

    # Продлеваем подписки всем у кого она активна
    extended_count = 0
    if freeze_seconds > 0:
        async with async_session_maker() as session:
            now = datetime.now(timezone.utc)
            result = await session.execute(
                select(User).where(
                    User.subscription != SubscriptionPlan.FREE,
                    User.subscription_until > now,
                )
            )
            users_with_sub = result.scalars().all()
            for u in users_with_sub:
                until = u.subscription_until
                if until.tzinfo is None:
                    until = until.replace(tzinfo=timezone.utc)
                u.subscription_until = until + timedelta(seconds=freeze_seconds)
                extended_count += 1
            await session.commit()

    # Рассылка о восстановлении
    async with async_session_maker() as session:
        result = await session.execute(select(User.id))
        user_ids = [row[0] for row in result.fetchall()]

    downtime_str = _format_duration(freeze_seconds)
    sent, failed = 0, 0
    for uid in user_ids:
        if uid == message.from_user.id:
            continue
        try:
            sub_note = (
                f"\n⏱ Подписка продлена на <b>{downtime_str}</b> — компенсация за простой."
                if extended_count > 0 else ""
            )
            await message.bot.send_message(
                uid,
                f"✅ <b>Бот снова работает!</b>\n\n"
                f"Обновление успешно завершено. Добро пожаловать обратно 🚀"
                f"{sub_note}",
            )
            sent += 1
        except Exception:
            failed += 1

    await message.answer(
        f"✅ <b>Режим обслуживания отключён</b>\n\n"
        f"⏱ Простой: <b>{downtime_str}</b>\n"
        f"📅 Продлено подписок: <b>{extended_count}</b>\n"
        f"📢 Уведомлено: {sent} пользователей (ошибок: {failed})"
    )


@router.message(IsAdmin(), Command("crm"))
async def cmd_crm_login(message: Message) -> None:
    code = secrets.token_hex(3).upper()
    r = _r()
    await r.setex(f"crm:login:{code}", 300, str(message.from_user.id))
    await message.answer(
        f"🔐 <b>Код для входа в CRM</b>\n\n"
        f"<code>{code}</code>\n\n"
        f"Действует <b>5 минут</b>. Одноразовый.",
    )


def _format_duration(seconds: int) -> str:
    if seconds < 60:
        return f"{seconds} сек"
    minutes = seconds // 60
    if minutes < 60:
        return f"{minutes} мин"
    hours = minutes // 60
    mins = minutes % 60
    return f"{hours} ч {mins} мин" if mins else f"{hours} ч"
