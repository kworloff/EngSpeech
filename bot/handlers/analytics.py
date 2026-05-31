from datetime import date, timedelta

from aiogram import F, Router
from aiogram.types import CallbackQuery
from sqlalchemy.ext.asyncio import AsyncSession

from bot.filters.admin import ADMIN_ID
from db.models import SubscriptionPlan, User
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
    avg_xp = avg_msgs * 10  # ~10 XP per message

    xp_needed = prog["needed"] - prog["in_level"]
    if avg_xp < 0.5:
        return f"📈 До уровня <b>{prog['next']}</b>: недостаточно данных"

    days_to_next = max(1, round(xp_needed / avg_xp))
    return f"📈 До уровня <b>{prog['next']}</b>: ~<b>{days_to_next} дн.</b> при текущем темпе"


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
        f"{forecast}"
    )
