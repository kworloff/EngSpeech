import json
import logging
import re
from datetime import datetime, timezone

from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message
from sqlalchemy.ext.asyncio import AsyncSession

from db.models import SubscriptionPlan, User
from services.ai_service import analyze_forward
from services.context_store import _r
from services.token_service import TOKEN_COSTS, deduct_tokens
from services.vocab_service import save_words
from services.xp_service import award_xp

router = Router()
log = logging.getLogger(__name__)

FREE_DAILY_LIMIT = 3
COST_KEY = "forward_analyze"

_LATIN_RE  = re.compile(r"[A-Za-z]")
_CYRILLIC_RE = re.compile(r"[А-Яа-яЁё]")
_MIN_LEN   = 20


def _is_english(text: str) -> bool:
    latin    = len(_LATIN_RE.findall(text))
    cyrillic = len(_CYRILLIC_RE.findall(text))
    if latin < 6:
        return False
    # majority latin
    return latin > cyrillic * 2


async def _get_daily_count(user_id: int) -> int:
    key = f"fwd:cnt:{user_id}:{datetime.now(timezone.utc).strftime('%Y%m%d')}"
    raw = await _r().get(key)
    try:
        return int(raw) if raw else 0
    except ValueError:
        return 0


async def _inc_daily_count(user_id: int) -> None:
    key = f"fwd:cnt:{user_id}:{datetime.now(timezone.utc).strftime('%Y%m%d')}"
    await _r().incr(key)
    await _r().expire(key, 60 * 60 * 36)


def _result_kb(payload_key: str, words_count: int, has_words_to_save: bool) -> InlineKeyboardMarkup:
    rows = []
    if has_words_to_save:
        rows.append([InlineKeyboardButton(
            text=f"➕ Сохранить {words_count} слов",
            callback_data=f"fwd:save:{payload_key}",
        )])
    rows.append([InlineKeyboardButton(
        text="💬 Обсудить в чате",
        callback_data=f"fwd:discuss:{payload_key}",
    )])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def _format_analysis(text: str, analysis: dict) -> str:
    parts = ["🔁 <b>Разбор пересланного</b>\n"]

    if analysis.get("context"):
        parts.append(f"<i>{analysis['context']}</i>\n")

    preview = text if len(text) <= 280 else text[:280] + "…"
    parts.append(f"<blockquote>{preview}</blockquote>")

    if analysis.get("translation"):
        parts.append(f"\n📝 <b>Перевод</b>\n{analysis['translation']}")

    idioms = analysis.get("idioms") or []
    if idioms:
        parts.append("\n💡 <b>Идиомы и конструкции</b>")
        for it in idioms:
            phrase  = it.get("phrase", "")
            meaning = it.get("meaning", "")
            literal = it.get("literal", "")
            line = f"• <b>{phrase}</b> — {meaning}"
            if literal:
                line += f"\n  <i>дословно: {literal}</i>"
            parts.append(line)

    key_words = analysis.get("key_words") or []
    if key_words:
        parts.append(f"\n📚 <b>Ключевые слова ({len(key_words)})</b>")
        for w in key_words:
            word    = w.get("word", "")
            translation = w.get("translation", "")
            tr      = w.get("transcription", "")
            line = f"• <b>{word}</b>"
            if tr:
                line += f" <code>{tr}</code>"
            if translation:
                line += f" — {translation}"
            parts.append(line)

    return "\n".join(parts)


# ── Main handler: catches forwards BEFORE chat handler ────────────────────────

@router.message(
    F.forward_date,
    F.text,
)
async def handle_forward(message: Message, user: User, session: AsyncSession) -> None:
    text = (message.text or "").strip()

    if len(text) < _MIN_LEN:
        # Too short — ignore, let other handlers (or none) process it
        return

    if not _is_english(text):
        await message.answer(
            "🤔 Похоже, это не английский текст. "
            "Я разбираю только английские пересланные сообщения.",
        )
        return

    is_paid = user.subscription in (SubscriptionPlan.PRO, SubscriptionPlan.PREMIUM)

    # Daily limit for Free / Basic
    if not is_paid:
        cnt = await _get_daily_count(user.id)
        if cnt >= FREE_DAILY_LIMIT:
            await message.answer(
                f"⚠️ Лимит разборов на сегодня исчерпан ({FREE_DAILY_LIMIT}/день).\n\n"
                f"Оформи <b>Pro</b> в разделе 💎 Тарифы — будет без лимитов.",
            )
            return

    # Charge 1 token for non-Pro/Premium
    cost = TOKEN_COSTS.get(COST_KEY, 1)
    if not is_paid:
        ok = await deduct_tokens(session, user, COST_KEY)
        await session.commit()
        if not ok:
            await message.answer(
                f"🪙 Нужен <b>{cost}</b> токен на разбор. У тебя <b>{user.tokens}</b>.\n"
                "Пополни баланс в 💎 Тарифы → 🪙 Токены.",
            )
            return

    wait = await message.answer("🔍 Разбираю текст...")
    try:
        analysis = await analyze_forward(text, user.level or "B1", native_lang=user.native_lang or "ru")
    except Exception as e:
        log.exception("analyze_forward failed: %s", e)
        await wait.delete()
        await message.answer("😕 Не получилось разобрать сообщение. Попробуй ещё раз.")
        return
    await wait.delete()

    if not is_paid:
        await _inc_daily_count(user.id)

    key_words = analysis.get("key_words") or []
    has_words = len(key_words) > 0

    # Stash result in Redis for the save/discuss callbacks
    payload_key = f"{user.id}:{message.message_id}"
    payload = {
        "text": text[:2000],
        "words": key_words,
    }
    await _r().setex(f"fwd:payload:{payload_key}", 60 * 60, json.dumps(payload))

    await message.answer(
        _format_analysis(text, analysis),
        reply_markup=_result_kb(payload_key, len(key_words), has_words),
    )


# ── Callbacks ─────────────────────────────────────────────────────────────────

@router.callback_query(F.data.startswith("fwd:save:"))
async def cb_save_words(call: CallbackQuery, user: User, session: AsyncSession) -> None:
    payload_key = call.data[len("fwd:save:"):]
    raw = await _r().get(f"fwd:payload:{payload_key}")
    if not raw:
        await call.answer("Данные устарели, перешли сообщение заново.", show_alert=True)
        return

    payload = json.loads(raw)
    words = payload.get("words") or []
    if not words:
        await call.answer("Нет слов для сохранения.", show_alert=True)
        return

    saved = await save_words(session, user.id, words)

    # XP for saving (capped at 5 to avoid farming)
    for _ in range(min(saved, 5)):
        await award_xp(session, user, "save_word")
    await session.commit()

    await call.answer(f"✅ Сохранено: {saved}")
    try:
        await call.message.edit_reply_markup(reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text=f"✅ Сохранено {saved} слов", callback_data="noop")],
        ]))
    except TelegramBadRequest:
        pass


@router.callback_query(F.data.startswith("fwd:discuss:"))
async def cb_discuss(call: CallbackQuery, user: User) -> None:
    payload_key = call.data[len("fwd:discuss:"):]
    raw = await _r().get(f"fwd:payload:{payload_key}")
    if not raw:
        await call.answer("Данные устарели.", show_alert=True)
        return

    payload = json.loads(raw)
    text = payload.get("text", "")
    await call.answer()
    # Just hand-off back to the user: prompt them to reply with their question.
    # Easier than splicing into chat context (which is complex)
    await call.message.answer(
        "💬 Напиши вопрос про этот текст по-английски — я отвечу в обычном чате.\n\n"
        f"<i>Контекст:</i>\n<blockquote>{text[:300]}</blockquote>",
    )


@router.callback_query(F.data == "noop")
async def cb_noop(call: CallbackQuery) -> None:
    await call.answer()
