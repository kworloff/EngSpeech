from datetime import date, timedelta

from aiogram import F, Router
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from bot.filters.admin import ADMIN_ID
from db.models import PronunciationSession, SubscriptionPlan, User
from services.pronunciation_service import ACCENT_LABELS
from services.xp_service import get_progress

router = Router()


def _bar_chart(activity_log: dict) -> str:
    today = date.today()
    days = [today - timedelta(days=i) for i in range(6, -1, -1)]
    values = [activity_log.get(d.isoformat(), 0) for d in days]
    max_val = max(values) or 1
    day_names = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]
    lines = []
    for d, val in zip(days, values):
        bar_len = round(val / max_val * 8)
        bar = "█" * bar_len + "░" * (8 - bar_len)
        lines.append(f"{day_names[d.weekday()]} {d.strftime('%d')} │{bar}│ {val}")
    return "\n".join(lines)


def _forecast(user: User, activity_log: dict) -> str:
    prog = get_progress(user)
    if prog["is_max"]:
        return "🏆 Максимальный уровень достигнут!"

    today = date.today()
    last7 = [activity_log.get((today - timedelta(days=i)).isoformat(), 0) for i in range(7)]
    avg_msgs = sum(last7) / 7
    avg_xp = avg_msgs * 10

    xp_needed = prog["needed"] - prog["in_level"]
    if avg_xp < 0.5:
        return f"📈 До уровня <b>{prog['next']}</b>: недостаточно данных"

    days_to_next = max(1, round(xp_needed / avg_xp))
    return f"📈 До уровня <b>{prog['next']}</b>: ~<b>{days_to_next} дн.</b> при текущем темпе"


def _analytics_kb(user: User) -> InlineKeyboardMarkup:
    accent_label = ACCENT_LABELS.get(user.target_accent or "", "не задан")
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🎤 Динамика произношения", callback_data="analytics:pronun")],
        [InlineKeyboardButton(text=f"🗣 Акцент: {accent_label}", callback_data="accent:menu")],
    ])


def _pronun_trend_chart(sessions: list) -> str:
    if not sessions:
        return "<i>Нет данных</i>"
    lines = []
    for s in sessions[-10:]:
        overall = int(s.overall)
        bar_len = round(overall / 10)
        bar = "█" * bar_len + "░" * (10 - bar_len)
        ts = s.created_at.strftime("%d.%m")
        lines.append(f"{ts} │{bar}│ {overall}")
    return "\n".join(lines)


@router.callback_query(F.data == "analytics:show")
async def show_analytics(call: CallbackQuery, user: User, session: AsyncSession) -> None:
    await call.answer()

    if user.subscription != SubscriptionPlan.PREMIUM and user.id != ADMIN_ID:
        await call.message.answer(
            "📈 <b>Аналитика — только для Premium</b>\n\n"
            "• График активности по дням\n"
            "• Топ слабых мест\n"
            "• Прогноз достижения следующего уровня\n\n"
            "Оформи <b>Premium</b> в разделе 💎 Тарифы"
        )
        return

    log = user.activity_log or {}
    today = date.today()
    last7_vals = [log.get((today - timedelta(days=i)).isoformat(), 0) for i in range(7)]
    total7 = sum(last7_vals)
    avg7 = round(total7 / 7, 1)

    chart = _bar_chart(log)
    forecast = _forecast(user, log)

    weak = user.weak_topics or []
    weak_block = ("• " + "\n• ".join(weak[:5])) if weak else "<i>Слабых тем нет — отлично!</i>"

    prog = get_progress(user)
    xp_detail = ""
    if not prog["is_max"]:
        xp_detail = f"\nДо {prog['next']}: <b>{prog['in_level']} / {prog['needed']} XP</b> ({prog['percent']}%)"

    await call.message.answer(
        f"📈 <b>Аналитика</b>\n\n"
        f"<b>Активность — последние 7 дней</b>\n"
        f"<code>{chart}</code>\n\n"
        f"За 7 дней: <b>{total7} сообщ.</b>  ·  Среднее: <b>{avg7}/день</b>\n\n"
        f"<b>Слабые темы</b>\n{weak_block}\n\n"
        f"<b>XP и прогресс</b>\n"
        f"Всего XP: <b>{user.xp}</b>{xp_detail}\n\n"
        f"{forecast}",
        reply_markup=_analytics_kb(user),
    )


@router.callback_query(F.data == "analytics:pronun")
async def cb_pronun_trend(call: CallbackQuery, user: User, session: AsyncSession) -> None:
    await call.answer()

    if user.subscription not in (SubscriptionPlan.PRO, SubscriptionPlan.PREMIUM) and user.id != ADMIN_ID:
        await call.answer("Доступно на Pro и Premium", show_alert=True)
        return

    rows = (await session.execute(
        select(PronunciationSession)
        .where(PronunciationSession.user_id == user.id)
        .order_by(PronunciationSession.created_at)
        .limit(10)
    )).scalars().all()

    if not rows:
        await call.message.answer(
            "🎤 <b>Динамика произношения</b>\n\n"
            "<i>Данных ещё нет. Отправь голосовое сообщение — и первая оценка появится здесь.</i>"
        )
        return

    chart = _pronun_trend_chart(rows)
    avg_acc = round(sum(r.accuracy for r in rows) / len(rows))
    avg_flu = round(sum(r.fluency for r in rows) / len(rows))
    avg_ov = round(sum(r.overall for r in rows) / len(rows))
    avg_wpm = round(sum(r.wpm for r in rows) / len(rows))

    trend = ""
    if len(rows) >= 3:
        first3 = sum(r.overall for r in rows[:3]) / 3
        last3 = sum(r.overall for r in rows[-3:]) / 3
        diff = round(last3 - first3)
        if diff > 0:
            trend = f"\n📈 Прогресс за период: <b>+{diff} балл.</b>"
        elif diff < 0:
            trend = f"\n📉 Изменение за период: <b>{diff} балл.</b>"
        else:
            trend = "\n➡️ Результат стабилен"

    await call.message.answer(
        f"🎤 <b>Динамика произношения</b> (последние {len(rows)} сессий)\n\n"
        f"<code>{chart}</code>\n\n"
        f"📊 Средняя точность: <b>{avg_acc}/100</b>\n"
        f"🌊 Средняя беглость: <b>{avg_flu}/100</b>\n"
        f"⭐ Средний общий: <b>{avg_ov}/100</b>\n"
        f"💬 Средний темп: <b>{avg_wpm} слов/мин</b>"
        f"{trend}"
    )


@router.callback_query(F.data == "accent:menu")
async def cb_accent_menu(call: CallbackQuery, user: User) -> None:
    await call.answer()
    current = ACCENT_LABELS.get(user.target_accent or "", "не задан")
    await call.message.answer(
        f"🗣 <b>Целевой акцент</b>\n\n"
        f"Текущий: <b>{current}</b>\n\n"
        "Бот будет произносить ответы с выбранным акцентом.\n"
        "Это поможет тебе привыкнуть к нужному варианту произношения.",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🇺🇸 American", callback_data="accent:set:american")],
            [InlineKeyboardButton(text="🇬🇧 British",  callback_data="accent:set:british")],
            [InlineKeyboardButton(text="🌐 Neutral",   callback_data="accent:set:neutral")],
        ]),
    )


@router.callback_query(F.data.startswith("accent:set:"))
async def cb_accent_set(call: CallbackQuery, user: User, session: AsyncSession) -> None:
    accent = call.data.split(":")[2]
    if accent not in ("american", "british", "neutral"):
        await call.answer("Неизвестный акцент")
        return

    user.target_accent = accent
    await session.commit()

    label = ACCENT_LABELS[accent]
    await call.answer(f"Акцент: {label}", show_alert=True)
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except Exception:
        pass
    await call.message.answer(
        f"✅ Целевой акцент установлен: <b>{label}</b>\n\n"
        "<i>Бот будет озвучивать ответы с этим акцентом.</i>"
    )
