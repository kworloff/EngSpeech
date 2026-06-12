import re
from datetime import date, datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from db.models import User

# Кумулятивный XP-порог для каждого уровня
LEVEL_XP = {
    "A1": 0,
    "A2": 300,
    "B1": 1000,
    "B2": 2500,
    "C1": 5000,
    "C2": 9000,
}

LEVELS_ORDER = ["A1", "A2", "B1", "B2", "C1", "C2"]

XP_REWARDS = {
    "chat_message": 10,
    "topic_start": 5,
    "clarify": 3,
    "explain": 2,
    "rephrase": 2,
    "translate": 2,
    "save_word": 3,
    "card_correct": 5,
    "card_wrong": 1,
    "test_complete": 50,
    "assess_session": 15,
    "lesson_exercise_correct": 5,
    "lesson_complete": 5,
    "lesson_mastered": 50,  # ≥80% — тема убирается из weak_topics
    "daily_word": 3,
    "daily_phrase": 2,
    "daily_quiz_complete": 15,
    "checkin_complete": 20,
    "pronunciation_good": 5,    # overall >= 70
    "pronunciation_great": 15,  # overall >= 85
    "shadow_attempt": 10,       # любая попытка шэдоуинга
    "shadow_good": 20,          # score >= 70
    "duel_win": 20,
    "duel_draw": 10,
    "duel_loss": 5,
}

# Штрафы
CARD_REGRESSION_PENALTY = 5      # забыл слово которое знал
STREAK_BREAK_PERCENT = 10        # 10% slice от streak_xp при сливе стрика
MIN_WORDS_FOR_XP = 3             # анти-фарм: меньше — 0 XP

# Декей за неактивность
DECAY_GRACE_DAYS = 3
DECAY_TIERS = [
    (7, 10),    # дни 4-7: -10/день
    (14, 15),   # дни 8-14: -15/день
    (10**9, 20),  # 15+: -20/день
]


def get_level_for_xp(xp: int) -> str:
    current = "A1"
    for level in LEVELS_ORDER:
        if xp >= LEVEL_XP[level]:
            current = level
    return current


def get_progress(user: User) -> dict:
    stated = user.level if user.level in LEVELS_ORDER else "A1"
    idx = LEVELS_ORDER.index(stated)
    current_threshold = LEVEL_XP[stated]

    if idx + 1 < len(LEVELS_ORDER):
        next_level = LEVELS_ORDER[idx + 1]
        next_threshold = LEVEL_XP[next_level]

        if user.xp >= current_threshold:
            # Normal: XP within current level tier
            in_level = user.xp - current_threshold
            needed = next_threshold - current_threshold
        else:
            # Decayed below threshold: show total XP towards next level so bar stays non-zero
            in_level = user.xp
            needed = next_threshold

        percent = min(100, int(in_level / needed * 100)) if needed else 100
        return {
            "current": stated,
            "next": next_level,
            "in_level": in_level,
            "needed": needed,
            "percent": percent,
            "is_max": False,
        }
    return {"current": stated, "next": None, "in_level": 0, "needed": 0, "percent": 100, "is_max": True}


def progress_bar(percent: int, width: int = 10) -> str:
    filled = round(percent / 100 * width)
    return "▰" * filled + "▱" * (width - filled)


def initial_xp_for_level(level: str) -> int:
    return LEVEL_XP.get(level, 0)


def count_words(text: str) -> int:
    return len(re.findall(r"\b\w+\b", text or ""))


def _check_level_up(user: User, old_level: str) -> str | None:
    new_level = get_level_for_xp(user.xp)
    if LEVELS_ORDER.index(new_level) > LEVELS_ORDER.index(old_level):
        user.level = new_level
        return new_level
    return None


def _check_demotion(user: User, old_level: str) -> str | None:
    new_level = get_level_for_xp(user.xp)
    if LEVELS_ORDER.index(new_level) < LEVELS_ORDER.index(old_level):
        user.level = new_level
        return new_level
    return None


def _log_xp_today(user: User, amount: int) -> None:
    key = f"xp_{date.today().isoformat()}"
    log = dict(user.activity_log or {})
    log[key] = log.get(key, 0) + amount
    user.activity_log = log


async def award_xp(session: AsyncSession, user: User, action: str) -> str | None:
    """Стандартное начисление XP. Возвращает новый уровень при level-up."""
    amount = XP_REWARDS.get(action, 0)
    if amount == 0:
        return None

    old_level = user.level if user.level in LEVELS_ORDER else "A1"
    user.xp += amount
    user.streak_xp += amount
    _log_xp_today(user, amount)
    return _check_level_up(user, old_level)


async def award_custom_xp(session: AsyncSession, user: User, amount: int) -> str | None:
    """Начисление произвольного количества XP (ачивки, бонусы)."""
    if amount <= 0:
        return None
    old_level = user.level if user.level in LEVELS_ORDER else "A1"
    user.xp += amount
    user.streak_xp += amount
    _log_xp_today(user, amount)
    return _check_level_up(user, old_level)


async def award_chat_xp(session: AsyncSession, user: User, text: str) -> tuple[str | None, bool]:
    """Награда за чат с анти-фарм. Возвращает (level_up, was_farm)."""
    if count_words(text) < MIN_WORDS_FOR_XP:
        return None, True
    return await award_xp(session, user, "chat_message"), False


async def award_chat_xp_scored(
    session: AsyncSession,
    user: User,
    text: str,
    metrics: dict,
) -> tuple[str | None, bool, int]:
    """
    Награда за чат с AI-скорингом.
    Возвращает (level_up, was_farm, xp_amount).
    XP = clamp(score*2 + vocab*2, 5, 30). Если < 3 слов — 0 XP.
    """
    if count_words(text) < MIN_WORDS_FOR_XP:
        return None, True, 0

    score = metrics.get("score", 5)
    vocab = metrics.get("vocab", 0)
    if not isinstance(score, int):
        score = 5
    if not isinstance(vocab, int):
        vocab = 0

    score = max(1, min(10, score))
    vocab = max(0, min(5, vocab))

    xp = max(5, min(30, score * 2 + vocab * 2))

    old_level = user.level if user.level in LEVELS_ORDER else "A1"
    user.xp += xp
    user.streak_xp += xp
    _log_xp_today(user, xp)
    return _check_level_up(user, old_level), False, xp


async def award_card_xp(
    session: AsyncSession,
    user: User,
    knew: bool,
    repetitions_before: int,
) -> tuple[str | None, str | None, int]:
    """
    Награда/штраф за карточку.
    Возвращает (level_up, demoted_to, xp_change).
    """
    old_level = user.level if user.level in LEVELS_ORDER else "A1"

    if knew:
        delta = XP_REWARDS["card_correct"]
        user.xp += delta
        user.streak_xp += delta
        _log_xp_today(user, delta)
        return _check_level_up(user, old_level), None, delta

    # Не знал
    if repetitions_before >= 2:
        # Регрессия — забыл то что знал
        delta = -CARD_REGRESSION_PENALTY
        user.xp = max(0, user.xp + delta)
        return None, _check_demotion(user, old_level), delta

    # Просто не знал новое слово
    delta = XP_REWARDS["card_wrong"]
    user.xp += delta
    user.streak_xp += delta
    _log_xp_today(user, delta)
    return _check_level_up(user, old_level), None, delta


def _calculate_decay(days_inactive: int) -> int:
    """Подсчитывает суммарный декей за период бездействия."""
    if days_inactive <= DECAY_GRACE_DAYS:
        return 0
    total = 0
    for day in range(DECAY_GRACE_DAYS + 1, days_inactive + 1):
        for threshold, rate in DECAY_TIERS:
            if day <= threshold:
                total += rate
                break
    return total


async def process_activity(session: AsyncSession, user: User) -> dict:
    """
    Вызывается в начале любого активного хендлера.
    Применяет декей и обновляет стрик. Возвращает события.
    """
    events = {
        "decay": 0,
        "demoted_to": None,
        "streak_broken": False,
        "streak_penalty": 0,
        "old_streak": user.streak,
        "streak_continued": False,
        "streak_new": False,
    }

    now = datetime.now(timezone.utc)
    last = user.last_active
    if last and last.tzinfo is None:
        last = last.replace(tzinfo=timezone.utc)

    # Декей за неактивность (lazy)
    if last:
        days_inactive = (now.date() - last.date()).days
        decay = _calculate_decay(days_inactive)
        if decay > 0:
            # Лимит: не падать ниже стартового порога предыдущего уровня
            old_level = user.level if user.level in LEVELS_ORDER else "A1"
            current_idx = LEVELS_ORDER.index(old_level)
            floor = LEVEL_XP[LEVELS_ORDER[max(0, current_idx - 1)]]
            max_decay = max(0, user.xp - floor)
            decay = min(decay, max_decay)

            if decay > 0:
                user.xp = max(0, user.xp - decay)
                events["decay"] = decay
                demoted = _check_demotion(user, old_level)
                if demoted:
                    events["demoted_to"] = demoted

    # Стрик
    if not last:
        user.streak = 1
        user.streak_xp = 0
        events["streak_new"] = True
    else:
        gap = (now.date() - last.date()).days
        if gap == 0:
            pass  # тот же день
        elif gap == 1:
            user.streak += 1
            events["streak_continued"] = True
        else:
            # Стрик сломан — штраф 10% от streak_xp
            penalty = int(user.streak_xp * STREAK_BREAK_PERCENT / 100)
            old_level = user.level if user.level in LEVELS_ORDER else "A1"
            if penalty > 0:
                user.xp = max(0, user.xp - penalty)
                demoted = _check_demotion(user, old_level)
                if demoted and not events["demoted_to"]:
                    events["demoted_to"] = demoted
            events["streak_broken"] = True
            events["streak_penalty"] = penalty
            user.streak = 1
            user.streak_xp = 0

    user.last_active = now
    return events


def format_activity_notice(events: dict) -> str | None:
    """Собирает уведомление по событиям process_activity. None если ничего интересного."""
    parts = []
    if events.get("decay"):
        d = events["decay"]
        parts.append(f"⏳ За время неактивности списано <b>−{d} XP</b>")
    if events.get("streak_broken") and events.get("old_streak", 0) > 0:
        p = events["streak_penalty"]
        old = events["old_streak"]
        parts.append(
            f"💔 Стрик <b>{old} дн.</b> сломан — "
            + (f"−{p} XP" if p else "штрафа нет, ты только начал копить")
        )
    if events.get("demoted_to"):
        parts.append(f"📉 Уровень понижен до <b>{events['demoted_to']}</b>")
    if events.get("streak_continued"):
        parts.append("🔥 Стрик продолжается!")

    if not parts:
        return None
    return "\n".join(parts)


async def award_pronunciation_xp(session: "AsyncSession", user: "User", overall: float) -> int:
    """Award XP based on pronunciation overall score. Returns XP delta (0 if nothing awarded)."""
    if overall >= 85:
        action = "pronunciation_great"
    elif overall >= 70:
        action = "pronunciation_good"
    else:
        return 0

    delta = XP_REWARDS[action]
    user.xp += delta
    _log_xp_today(user, delta)
    level_up = get_level_for_xp(user.xp)
    if level_up != user.level:
        user.level = level_up
    return delta
