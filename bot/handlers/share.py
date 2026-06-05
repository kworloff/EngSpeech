from datetime import datetime, timedelta, timezone

from aiogram import F, Router
from aiogram.types import (
    BufferedInputFile,
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.ext.asyncio import AsyncSession

from sqlalchemy import select

from db.models import PronunciationSession, SubscriptionPlan, User
from services.story_cards import (
    render_growth,
    render_level,
    render_pronunciation,
    render_shadowing,
    render_streak,
    render_today,
)
from services.xp_service import LEVELS_ORDER, get_progress

router = Router()

SHARE_COOLDOWN_DAYS = 7
SHARE_REWARD_DAYS = 1

LEVEL_DESCRIPTIONS = {
    "A1": "Beginner",
    "A2": "Elementary",
    "B1": "Intermediate",
    "B2": "Upper-Intermediate",
    "C1": "Advanced",
    "C2": "Mastery",
}


def _menu_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Level", callback_data="story:level")],
        [InlineKeyboardButton(text="Today", callback_data="story:today")],
        [InlineKeyboardButton(text="Monthly Growth", callback_data="story:growth")],
        [InlineKeyboardButton(text="Pronunciation", callback_data="story:pronun")],
        [InlineKeyboardButton(text="Voice Streak", callback_data="story:streak")],
    ])


def _share_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(
            text="Shared to story  ·  +1 day",
            callback_data="share:claim",
            style="success",
        )],
        [InlineKeyboardButton(text="← Other stories", callback_data="story:menu")],
    ])


async def _generate_async(user: User, kind: str, session: AsyncSession) -> bytes:
    prog = get_progress(user)

    if kind == "level":
        desc = LEVEL_DESCRIPTIONS.get(user.level, "")
        return render_level(
            level=user.level or "A1",
            description=desc,
            percent_to_next=prog["percent"],
            next_level=prog["next"],
        )

    if kind == "today":
        minutes = max(1, int(user.messages_today * 0.5))
        mistakes = max(0, int(user.messages_today * 0.4))
        return render_today(minutes=minutes, mistakes=mistakes)

    if kind == "growth":
        cur = user.level if user.level in LEVELS_ORDER else "A1"
        idx = LEVELS_ORDER.index(cur)
        nxt = LEVELS_ORDER[min(idx + 1, len(LEVELS_ORDER) - 1)]
        if nxt == cur:
            nxt = LEVELS_ORDER[idx]
        now = datetime.utcnow()
        period = now.strftime("%B")
        return render_growth(
            period=period,
            from_level=cur,
            to_level=nxt,
            percent=prog["percent"],
            metric="overall progress",
        )

    if kind == "pronun":
        rows = (await session.execute(
            select(PronunciationSession)
            .where(PronunciationSession.user_id == user.id)
            .order_by(PronunciationSession.created_at.desc())
            .limit(5)
        )).scalars().all()

        if rows:
            score = round(sum(r.overall for r in rows) / len(rows))
            best = round(max(r.overall for r in rows))
            top = max(5, 100 - best + 5)
            encouragement = "Native-like" if best >= 90 else ("Keep going" if best < 75 else "Almost there")
        else:
            # fallback to level-based estimate
            score = {"A1": 62, "A2": 70, "B1": 78, "B2": 85, "C1": 91, "C2": 96}.get(user.level, 75)
            top = max(5, 100 - score + 5)
            encouragement = "Keep going" if score < 90 else "Native-like"
        return render_pronunciation(score=score, top_percent=top, encouragement=encouragement)

    if kind == "streak":
        return render_streak(days=user.streak or 0)

    return render_level(user.level or "A1", LEVEL_DESCRIPTIONS.get(user.level, ""), prog["percent"], prog["next"])


@router.message(F.text == "📸 Карточка прогресса")
async def menu_share_card(message: Message) -> None:
    await message.answer(
        "<b>Choose your story</b>\n\n"
        "Pick what you want to share. Each card is a single moment — clean, premium, ready for stories.",
        reply_markup=_menu_kb(),
    )


@router.callback_query(F.data == "story:menu")
async def cb_menu(call: CallbackQuery) -> None:
    try:
        await call.answer()
    except Exception:
        pass
    try:
        await call.message.edit_text(
            "<b>Choose your story</b>\n\nPick what you want to share.",
            reply_markup=_menu_kb(),
        )
    except Exception:
        await call.message.answer("<b>Choose your story</b>", reply_markup=_menu_kb())


@router.callback_query(F.data.startswith("story:"))
async def cb_story(call: CallbackQuery, user: User, session: AsyncSession) -> None:
    kind = call.data.split(":")[1]
    if kind == "menu":
        return  # handled above

    try:
        await call.answer()
    except Exception:
        pass

    try:
        png = await _generate_async(user, kind, session)
    except Exception as e:
        await call.message.answer(f"Не получилось сгенерировать: {e}")
        return

    photo = BufferedInputFile(png, filename=f"engspeech_{kind}.png")
    now = datetime.now(timezone.utc)
    last = user.last_share_reward_at
    if last and last.tzinfo is None:
        last = last.replace(tzinfo=timezone.utc)

    if last and now - last < timedelta(days=SHARE_COOLDOWN_DAYS):
        days_left = SHARE_COOLDOWN_DAYS - (now - last).days
        caption = f"Share reward already claimed.  Next available in {days_left}d."
        await call.message.answer_photo(photo, caption=caption)
    else:
        await call.message.answer_photo(
            photo,
            caption="Share to your story  →  get +1 day of your current plan.",
            reply_markup=_share_kb(),
        )


@router.callback_query(F.data == "share:claim")
async def cb_share_claim(call: CallbackQuery, user: User, session: AsyncSession) -> None:
    now = datetime.now(timezone.utc)
    last = user.last_share_reward_at
    if last and last.tzinfo is None:
        last = last.replace(tzinfo=timezone.utc)

    if last and now - last < timedelta(days=SHARE_COOLDOWN_DAYS):
        days_left = SHARE_COOLDOWN_DAYS - (now - last).days
        try:
            await call.answer(f"Already claimed. Next in {days_left}d.", show_alert=True)
        except Exception:
            pass
        return

    if user.subscription == SubscriptionPlan.FREE:
        try:
            await call.answer(
                "Available on paid plans. Activate a promo code or upgrade to extend with shares.",
                show_alert=True,
            )
        except Exception:
            pass
        return

    current = user.subscription_until
    if current and current.tzinfo is None:
        current = current.replace(tzinfo=timezone.utc)
    base = max(current, now) if current else now
    user.subscription_until = base + timedelta(days=SHARE_REWARD_DAYS)
    user.last_share_reward_at = now
    await session.commit()

    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except Exception:
        pass

    try:
        await call.answer(f"+{SHARE_REWARD_DAYS} day added to {user.subscription}.", show_alert=True)
    except Exception:
        pass

    await call.message.answer(
        f"<b>Reward claimed</b>\n\n"
        f"+{SHARE_REWARD_DAYS} day on <b>{user.subscription}</b>\n"
        f"Active until {user.subscription_until.strftime('%d %b %Y')}\n\n"
        f"<i>Next reward available in {SHARE_COOLDOWN_DAYS} days.</i>"
    )
