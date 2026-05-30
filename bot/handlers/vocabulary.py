from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from bot.keyboards.vocab_kb import vocab_menu, word_card_back, word_card_front, words_list
from db.models import User
from services.vocab_service import (
    delete_word,
    get_due_count,
    get_due_word_ids,
    get_word,
    get_word_count,
    get_words_page,
    sm2_update,
)

router = Router()

# user_id → list of remaining word_ids for current review session
_review_sessions: dict[int, list[int]] = {}


# ── Menu ──────────────────────────────────────────────────────────────────────

@router.message(F.text == "📚 Словарь")
async def menu_vocabulary(message: Message, user: User, session: AsyncSession) -> None:
    word_count = await get_word_count(session, user.id)
    due_count = await get_due_count(session, user.id)

    if word_count == 0:
        await message.answer(
            "📚 <b>Мой словарь</b>\n\n"
            "Словарь пока пуст.\n\n"
            "Слова добавляются автоматически — нажми кнопку <b>📚 Слова</b> под любым ответом в чате."
        )
        return

    kb = vocab_menu(word_count, due_count)
    due_text = f"  |  🔔 к повторению: <b>{due_count}</b>" if due_count else ""
    await message.answer(
        f"📚 <b>Мой словарь</b>\n\n"
        f"Слов сохранено: <b>{word_count}</b>{due_text}\n\n"
        "<i>Нажми 🃏 Повторять чтобы начать карточки,\n"
        "или 📋 Все слова чтобы просмотреть список.</i>",
        reply_markup=kb,
    )


@router.callback_query(F.data == "vocab:menu")
async def cb_vocab_menu(call: CallbackQuery, user: User, session: AsyncSession) -> None:
    await call.answer()
    word_count = await get_word_count(session, user.id)
    due_count = await get_due_count(session, user.id)
    kb = vocab_menu(word_count, due_count)
    due_text = f"  |  🔔 к повторению: <b>{due_count}</b>" if due_count else ""
    try:
        await call.message.edit_text(
            f"📚 <b>Мой словарь</b>\n\n"
            f"Слов сохранено: <b>{word_count}</b>{due_text}\n\n"
            "<i>Нажми 🃏 Повторять чтобы начать карточки,\n"
            "или 📋 Все слова чтобы просмотреть список.</i>",
            reply_markup=kb,
        )
    except TelegramBadRequest:
        pass


# ── Word list ──────────────────────────────────────────────────────────────────

@router.callback_query(F.data.startswith("vocab:list:"))
async def cb_vocab_list(call: CallbackQuery, user: User, session: AsyncSession) -> None:
    await call.answer()
    page = int(call.data.split(":")[2])
    words, total = await get_words_page(session, user.id, page)

    if not words:
        try:
            await call.message.edit_text("📚 Словарь пуст.", reply_markup=None)
        except TelegramBadRequest:
            pass
        return

    lines = []
    offset = page * 6
    for i, w in enumerate(words, offset + 1):
        trans = f" [{w.transcription}]" if w.transcription else ""
        lines.append(f"{i}. <b>{w.word}</b>{trans}\n    {w.translation}")

    text = (
        f"📚 <b>Мой словарь</b> · {total} слов\n\n"
        + "\n\n".join(lines)
        + "\n\n<i>Нажми на слово чтобы удалить его 🗑</i>"
    )
    try:
        await call.message.edit_text(text, reply_markup=words_list(words, page, total))
    except TelegramBadRequest:
        pass


@router.callback_query(F.data.startswith("vocab:delete:"))
async def cb_vocab_delete(call: CallbackQuery, user: User, session: AsyncSession) -> None:
    parts = call.data.split(":")
    word_id, page = int(parts[2]), int(parts[3])
    deleted = await delete_word(session, word_id, user.id)
    await call.answer("Удалено ✓" if deleted else "Не найдено")

    # Обновляем список
    words, total = await get_words_page(session, user.id, page)
    if not words and page > 0:
        page -= 1
        words, total = await get_words_page(session, user.id, page)

    if not words:
        try:
            await call.message.edit_text(
                "📚 Словарь пуст.\n\nСлова добавляются кнопкой <b>📚 Слова</b> в чате.",
                reply_markup=None,
            )
        except TelegramBadRequest:
            pass
        return

    lines = []
    offset = page * 6
    for i, w in enumerate(words, offset + 1):
        trans = f" [{w.transcription}]" if w.transcription else ""
        lines.append(f"{i}. <b>{w.word}</b>{trans}\n    {w.translation}")

    text = (
        f"📚 <b>Мой словарь</b> · {total} слов\n\n"
        + "\n\n".join(lines)
        + "\n\n<i>Нажми на слово чтобы удалить его 🗑</i>"
    )
    try:
        await call.message.edit_text(text, reply_markup=words_list(words, page, total))
    except TelegramBadRequest:
        pass


@router.callback_query(F.data == "vocab:noop")
async def cb_noop(call: CallbackQuery) -> None:
    await call.answer()


# ── Review / Spaced repetition ─────────────────────────────────────────────────

async def _send_card(
    call: CallbackQuery,
    session: AsyncSession,
    user_id: int,
    num: int,
    total: int,
) -> None:
    queue = _review_sessions.get(user_id, [])
    if not queue:
        await call.message.edit_text(
            f"🎉 <b>Повторение завершено!</b>\n\n"
            f"Пройдено карточек: <b>{total}</b>\n\n"
            "Следующее повторение — по расписанию интервального метода.",
            reply_markup=None,
        )
        return

    word = await get_word(session, queue[0], user_id)
    if not word:
        _review_sessions[user_id].pop(0)
        await _send_card(call, session, user_id, num, total)
        return

    await call.message.edit_text(
        f"🃏 <b>Карточка {num} из {total}</b>\n\n"
        f"<b>{word.word}</b>\n\n"
        "<i>Вспомни перевод и нажми «Показать»</i>",
        reply_markup=word_card_front(word.id, num, total),
    )


@router.callback_query(F.data == "vocab:review:start")
async def cb_review_start(call: CallbackQuery, user: User, session: AsyncSession) -> None:
    await call.answer()
    word_ids = await get_due_word_ids(session, user.id)
    if not word_ids:
        await call.answer("Нет слов для повторения сегодня.", show_alert=True)
        return

    _review_sessions[user.id] = list(word_ids)
    total = len(word_ids)

    word = await get_word(session, word_ids[0], user.id)
    if not word:
        return

    try:
        await call.message.edit_text(
            f"🃏 <b>Карточка 1 из {total}</b>\n\n"
            f"<b>{word.word}</b>\n\n"
            "<i>Вспомни перевод и нажми «Показать»</i>",
            reply_markup=word_card_front(word.id, 1, total),
        )
    except TelegramBadRequest:
        pass


@router.callback_query(F.data.startswith("vocab:reveal:"))
async def cb_reveal(call: CallbackQuery, user: User, session: AsyncSession) -> None:
    await call.answer()
    parts = call.data.split(":")
    word_id, num, total = int(parts[2]), int(parts[3]), int(parts[4])

    word = await get_word(session, word_id, user.id)
    if not word:
        await call.answer("Слово не найдено.", show_alert=True)
        return

    trans = f" [{word.transcription}]" if word.transcription else ""
    example = f"\n\n💬 <i>{word.examples[0]}</i>" if word.examples else ""

    try:
        await call.message.edit_text(
            f"🃏 <b>Карточка {num} из {total}</b>\n\n"
            f"<b>{word.word}</b>{trans}\n"
            f"➜ {word.translation}"
            f"{example}\n\n"
            "Ты это знал?",
            reply_markup=word_card_back(word_id, num, total),
        )
    except TelegramBadRequest:
        pass


@router.callback_query(F.data.startswith("vocab:know:") | F.data.startswith("vocab:dontknow:"))
async def cb_answer(call: CallbackQuery, user: User, session: AsyncSession) -> None:
    await call.answer()
    parts = call.data.split(":")
    action, word_id, num, total = parts[1], int(parts[2]), int(parts[3]), int(parts[4])
    knew = action == "know"

    queue = _review_sessions.get(user.id, [])
    if not queue or queue[0] != word_id:
        return

    word = await get_word(session, word_id, user.id)
    if word:
        sm2_update(word, knew)
        await session.commit()

    _review_sessions[user.id].pop(0)
    await _send_card(call, session, user.id, num + 1, total)
