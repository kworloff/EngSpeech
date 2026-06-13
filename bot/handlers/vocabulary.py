from bot.texts.strings import all_variants, t
import csv
import io

from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import BufferedInputFile, CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from bot.keyboards.vocab_kb import (
    collection_detail_kb,
    collections_kb,
    vocab_menu,
    word_card_input,
    words_list,
)
from bot.states.onboarding import Vocab
from db.models import SubscriptionPlan, User
from services.ai_service import check_translation, generate_collection, lookup_word
from services.vocab_service import (
    COLLECTIONS,
    delete_word,
    get_all_words,
    get_due_count,
    get_due_word_ids,
    get_word,
    get_word_count,
    get_words_page,
    save_words,
    sm2_update,
)
from services.xp_service import award_card_xp, format_activity_notice, process_activity

router = Router()

# user_id → list of remaining word_ids for current review session
_review_sessions: dict[int, list[int]] = {}


# ── Menu ──────────────────────────────────────────────────────────────────────

def _vocab_menu_text(word_count: int, due_count: int, lang: str = "ru") -> str:
    due_text = t(lang, "vocab_due").format(n=due_count) if due_count else ""
    return t(lang, "vocab_menu").format(count=word_count, due=due_text)


@router.message(F.text.in_(all_variants("menu_vocab")))
async def menu_vocabulary(message: Message, user: User, session: AsyncSession) -> None:
    word_count = await get_word_count(session, user.id)
    due_count = await get_due_count(session, user.id)
    kb = vocab_menu(word_count, due_count)
    await message.answer(_vocab_menu_text(word_count, due_count, user.native_lang or "ru"), reply_markup=kb)


@router.callback_query(F.data == "vocab:menu")
async def cb_vocab_menu(call: CallbackQuery, user: User, session: AsyncSession) -> None:
    await call.answer()
    word_count = await get_word_count(session, user.id)
    due_count = await get_due_count(session, user.id)
    kb = vocab_menu(word_count, due_count)
    try:
        await call.message.edit_text(_vocab_menu_text(word_count, due_count, user.native_lang or "ru"), reply_markup=kb)
    except TelegramBadRequest:
        pass


# ── Manual word add ────────────────────────────────────────────────────────────

@router.callback_query(F.data == "vocab:add")
async def cb_vocab_add(call: CallbackQuery, state: FSMContext) -> None:
    await call.answer()
    await state.set_state(Vocab.waiting_manual_word)
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except TelegramBadRequest:
        pass
    await call.message.answer(
        "➕ <b>Добавить слово</b>\n\n"
        "Напиши слово или фразу на английском — я найду перевод, транскрипцию и пример.\n\n"
        "<i>Или напиши /cancel чтобы отменить.</i>"
    )


@router.message(StateFilter(Vocab.waiting_manual_word), F.text.startswith("/cancel"))
async def handle_manual_word_cancel(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer("Отменено.")


@router.message(StateFilter(Vocab.waiting_manual_word), F.text & ~F.text.startswith("/"))
async def handle_manual_word_input(
    message: Message,
    user: User,
    session: AsyncSession,
    state: FSMContext,
) -> None:
    await state.clear()
    word_input = message.text.strip()

    await message.bot.send_chat_action(message.chat.id, "typing")
    use_pro = user.subscription in (SubscriptionPlan.PRO, SubscriptionPlan.PREMIUM)
    result = await lookup_word(word_input, level=user.level, use_pro=use_pro, native_lang=user.native_lang or "ru")

    if "error" in result:
        await message.answer(
            f"❌ <b>Не распознано</b>\n\n"
            f"«{word_input}» не похоже на английское слово или фразу.\n"
            "Попробуй другое."
        )
        return

    saved = await save_words(session, user.id, [result])
    word = result["word"]
    translation = result.get("translation", "")
    transcription = result.get("transcription", "")
    example = result.get("example", "")

    trans_line = f" [{transcription}]" if transcription else ""
    example_line = f"\n💬 <i>{example}</i>" if example else ""

    if saved:
        await message.answer(
            f"✅ <b>Добавлено!</b>\n\n"
            f"<b>{word}</b>{trans_line}\n"
            f"➜ {translation}{example_line}"
        )
    else:
        await message.answer(
            f"ℹ️ <b>Уже в словаре</b>\n\n"
            f"<b>{word}</b>{trans_line}\n"
            f"➜ {translation}{example_line}"
        )


# ── Collections ────────────────────────────────────────────────────────────────

@router.callback_query(F.data == "vocab:collections")
async def cb_vocab_collections(call: CallbackQuery) -> None:
    await call.answer()
    try:
        await call.message.edit_text(
            "📦 <b>Тематические коллекции</b>\n\n"
            "Готовые наборы слов по темам — 10 слов в каждом.\n"
            "Выбери коллекцию чтобы посмотреть слова и добавить их в словарь.",
            reply_markup=collections_kb(),
        )
    except TelegramBadRequest:
        pass


@router.callback_query(F.data.startswith("vocab:coll:") & ~F.data.startswith("vocab:coll:add:"))
async def cb_vocab_collection_detail(call: CallbackQuery) -> None:
    await call.answer()
    coll_id = call.data.split(":")[2]
    coll = COLLECTIONS.get(coll_id)
    if not coll:
        return

    lines = [f"📦 <b>{coll['name']}</b>\n"]
    for w in coll["words"]:
        trans = f" [{w['transcription']}]" if w.get("transcription") else ""
        lines.append(f"• <b>{w['word']}</b>{trans} — {w['translation']}")

    try:
        await call.message.edit_text(
            "\n".join(lines),
            reply_markup=collection_detail_kb(coll_id),
        )
    except TelegramBadRequest:
        pass


@router.callback_query(F.data == "vocab:coll:custom")
async def cb_vocab_custom_topic(call: CallbackQuery, state: FSMContext) -> None:
    await call.answer()
    await state.set_state(Vocab.waiting_custom_vocab_topic)
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except TelegramBadRequest:
        pass
    await call.message.answer(
        "✏️ <b>Слова по своей теме</b>\n\n"
        "Напиши тему на русском или английском — я сгенерирую 10 подходящих слов.\n\n"
        "<i>Примеры: медицина, cooking, финансы, спорт, технологии, кино...</i>\n\n"
        "Или /cancel чтобы отменить."
    )


@router.message(StateFilter(Vocab.waiting_custom_vocab_topic), F.text.startswith("/cancel"))
async def handle_custom_vocab_topic_cancel(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer("Отменено.")


@router.message(StateFilter(Vocab.waiting_custom_vocab_topic), F.text & ~F.text.startswith("/"))
async def handle_custom_vocab_topic_input(
    message: Message,
    user: User,
    session: AsyncSession,
    state: FSMContext,
) -> None:
    topic = message.text.strip()
    await state.clear()

    await message.bot.send_chat_action(message.chat.id, "typing")

    all_words = await get_all_words(session, user.id)
    exclude = [w.word for w in all_words]

    use_pro = user.subscription in (SubscriptionPlan.PRO, SubscriptionPlan.PREMIUM)
    generated = await generate_collection(topic, level=user.level, exclude_words=exclude, use_pro=use_pro, native_lang=user.native_lang or "ru")

    if not generated:
        await message.answer("Не удалось сгенерировать слова. Попробуй другую тему.")
        return

    saved = await save_words(session, user.id, generated)

    lines = [f"🤖 <b>Слова по теме: {topic}</b>\n"]
    for w in generated:
        trans = f" [{w.get('transcription', '')}]" if w.get("transcription") else ""
        lines.append(f"• <b>{w['word']}</b>{trans} — {w.get('translation', '')}")
    lines.append(f"\n✅ Добавлено в словарь: <b>{saved}</b> новых слов")

    await message.answer("\n".join(lines))


@router.callback_query(F.data.startswith("vocab:coll:gen:"))
async def cb_vocab_collection_generate(call: CallbackQuery, user: User, session: AsyncSession) -> None:
    await call.answer()
    coll_id = call.data.split(":")[3]
    coll = COLLECTIONS.get(coll_id)
    if not coll:
        return

    await call.message.bot.send_chat_action(call.message.chat.id, "typing")

    all_words = await get_all_words(session, user.id)
    exclude = [w.word for w in all_words]

    use_pro = user.subscription in (SubscriptionPlan.PRO, SubscriptionPlan.PREMIUM)
    topic_name = coll["name"].split(" ", 1)[1] if " " in coll["name"] else coll["name"]
    generated = await generate_collection(topic_name, level=user.level, exclude_words=exclude, use_pro=use_pro, native_lang=user.native_lang or "ru")

    if not generated:
        await call.message.answer("Не удалось сгенерировать слова. Попробуй ещё раз.")
        return

    saved = await save_words(session, user.id, generated)

    lines = [f"🤖 <b>Новые слова по теме {coll['name']}</b>\n"]
    for w in generated:
        trans = f" [{w.get('transcription', '')}]" if w.get("transcription") else ""
        lines.append(f"• <b>{w['word']}</b>{trans} — {w.get('translation', '')}")

    lines.append(f"\n✅ Добавлено в словарь: <b>{saved}</b> новых слов")

    await call.message.answer("\n".join(lines), reply_markup=collection_detail_kb(coll_id))


@router.callback_query(F.data.startswith("vocab:coll:add:"))
async def cb_vocab_collection_add(call: CallbackQuery, user: User, session: AsyncSession) -> None:
    await call.answer()
    coll_id = call.data.split(":")[3]
    coll = COLLECTIONS.get(coll_id)
    if not coll:
        return

    saved = await save_words(session, user.id, coll["words"])
    total = len(coll["words"])

    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except TelegramBadRequest:
        pass

    if saved == total:
        await call.message.answer(f"✅ Добавлено <b>{saved}</b> слов из коллекции «{coll['name']}».")
    elif saved > 0:
        already = total - saved
        await call.message.answer(
            f"✅ Добавлено <b>{saved}</b> новых слов. "
            f"<b>{already}</b> уже были в словаре."
        )
    else:
        await call.message.answer(f"ℹ️ Все слова из коллекции уже есть в вашем словаре.")


# ── Export ─────────────────────────────────────────────────────────────────────

@router.callback_query(F.data == "vocab:export:csv")
async def cb_vocab_export_csv(call: CallbackQuery, user: User, session: AsyncSession) -> None:
    await call.answer()
    words = await get_all_words(session, user.id)
    if not words:
        await call.answer("Словарь пуст.", show_alert=True)
        return

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["word", "translation", "transcription", "example", "interval", "repetitions"])
    for w in words:
        example = w.examples[0] if w.examples else ""
        writer.writerow([w.word, w.translation, w.transcription or "", example, w.interval, w.repetitions])

    data = buf.getvalue().encode("utf-8-sig")
    file = BufferedInputFile(data, filename="vocabulary.csv")
    await call.message.answer_document(
        file,
        caption=f"📤 Экспорт словаря: <b>{len(words)}</b> слов",
    )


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

async def _send_next_card(
    bot_msg_target,
    session: AsyncSession,
    user_id: int,
    state: FSMContext,
    num: int,
    total: int,
) -> None:
    """Отправляет следующую карточку или сообщение о завершении.
    bot_msg_target — Message или CallbackQuery.message."""
    queue = _review_sessions.get(user_id, [])
    if not queue:
        await state.clear()
        await bot_msg_target.answer(
            f"🎉 <b>Повторение завершено!</b>\n\n"
            f"Пройдено карточек: <b>{total}</b>\n\n"
            "Следующее повторение — по расписанию интервального метода.",
        )
        return

    word = await get_word(session, queue[0], user_id)
    if not word:
        _review_sessions[user_id].pop(0)
        await _send_next_card(bot_msg_target, session, user_id, state, num, total)
        return

    trans = f" [{word.transcription}]" if word.transcription else ""
    await state.set_state(Vocab.reviewing)
    await state.update_data(word_id=word.id, num=num, total=total)
    await bot_msg_target.answer(
        f"🃏 <b>Карточка {num} из {total}</b>\n\n"
        f"<b>{word.word}</b>{trans}\n\n"
        "<i>Напиши перевод на русский 👇</i>",
        reply_markup=word_card_input(word.id, num, total),
    )


@router.callback_query(F.data == "vocab:review:start")
async def cb_review_start(call: CallbackQuery, user: User, session: AsyncSession, state: FSMContext) -> None:
    await call.answer()
    word_ids = await get_due_word_ids(session, user.id)
    if not word_ids:
        await call.answer("Нет слов для повторения сегодня.", show_alert=True)
        return

    events = await process_activity(session, user)
    await session.commit()
    notice = format_activity_notice(events)
    if notice:
        await call.message.answer(notice)

    _review_sessions[user.id] = list(word_ids)
    total = len(word_ids)

    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except TelegramBadRequest:
        pass

    await _send_next_card(call.message, session, user.id, state, 1, total)


async def _process_answer(
    bot_msg_target,
    session: AsyncSession,
    state: FSMContext,
    user: User,
    knew: bool,
    word,
    user_answer: str | None,
    feedback: str,
    num: int,
    total: int,
) -> None:
    """Общая логика после получения ответа (знал/не знал)."""
    repetitions_before = word.repetitions
    sm2_update(word, knew)
    level_up, demoted, xp_change = await award_card_xp(session, user, knew, repetitions_before)
    await session.commit()

    trans = f" [{word.transcription}]" if word.transcription else ""
    example = f"\n💬 <i>{word.examples[0]}</i>" if word.examples else ""

    if knew:
        result_text = (
            f"✅ <b>{feedback or 'Правильно!'}</b>\n\n"
            f"<b>{word.word}</b>{trans}\n"
            f"➜ {word.translation}{example}"
        )
    else:
        attempt = f"\nТвой ответ: <i>{user_answer}</i>" if user_answer else ""
        result_text = (
            f"❌ <b>Не угадал</b>{attempt}\n\n"
            f"<b>{word.word}</b>{trans}\n"
            f"➜ {word.translation}{example}\n"
            f"<i>{feedback}</i>" if feedback else ""
        )

    await bot_msg_target.answer(result_text)

    _review_sessions[user.id].pop(0)
    await _send_next_card(bot_msg_target, session, user.id, state, num + 1, total)

    if xp_change < 0:
        await bot_msg_target.answer(
            f"📉 <i>Раньше знал — сейчас забыл: <b>{xp_change} XP</b>.</i>"
        )
    if demoted:
        await bot_msg_target.answer(f"📉 <b>Уровень понижен до {demoted}</b>")
    if level_up:
        await bot_msg_target.answer(f"🎉 <b>Новый уровень {level_up}!</b>")


@router.message(Vocab.reviewing, F.text & ~F.text.startswith("/"))
async def handle_vocab_answer(
    message: Message,
    user: User,
    session: AsyncSession,
    state: FSMContext,
) -> None:
    data = await state.get_data()
    word_id, num, total = data.get("word_id"), data.get("num"), data.get("total")
    if not word_id:
        await state.clear()
        return

    queue = _review_sessions.get(user.id, [])
    if not queue or queue[0] != word_id:
        await state.clear()
        return

    word = await get_word(session, word_id, user.id)
    if not word:
        return

    await message.bot.send_chat_action(message.chat.id, "typing")
    correct, feedback = await check_translation(word.word, word.translation, message.text, native_lang=user.native_lang or "ru")
    await _process_answer(message, session, state, user, correct, word, message.text, feedback, num, total)


@router.callback_query(F.data.startswith("vocab:dontknow:"), Vocab.reviewing)
async def cb_dontknow(call: CallbackQuery, user: User, session: AsyncSession, state: FSMContext) -> None:
    await call.answer()
    parts = call.data.split(":")
    word_id, num, total = int(parts[2]), int(parts[3]), int(parts[4])

    queue = _review_sessions.get(user.id, [])
    if not queue or queue[0] != word_id:
        return

    word = await get_word(session, word_id, user.id)
    if not word:
        return

    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except TelegramBadRequest:
        pass

    await _process_answer(call.message, session, state, user, False, word, None, "", num, total)
