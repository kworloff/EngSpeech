import asyncio
import time
from io import BytesIO

from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import BufferedInputFile, Message
from loguru import logger
from sqlalchemy.ext.asyncio import AsyncSession

from bot.filters.admin import ADMIN_ID
from bot.keyboards.main_kb import chat_actions
from db.models import PronunciationSession, SubscriptionPlan, User
from db.session import async_session_maker
from services import context_store as cs
from services.ai_service import chat, parse_chat_metrics
from services.funnel_service import log_event
from services.pronunciation_service import analyze_pronunciation, format_pronunciation_result, tts_voice_for_accent
from services.voice_service import english_only, transcribe, tts, tts_text
from services.xp_service import award_chat_xp_scored, award_pronunciation_xp, format_activity_notice, process_activity

router = Router()

MAX_CONTEXT = 10
SESSION_TIMEOUT = 30 * 60


BASIC_VOICE_LIMIT = 40


@router.message(F.voice)
async def handle_voice(message: Message, user: User, session: AsyncSession) -> None:
    from bot.keyboards.main_kb import upgrade_inline
    if user.subscription == SubscriptionPlan.BASIC and user.voices_today >= BASIC_VOICE_LIMIT:
        await message.answer(
            f"🔇 Лимит голосовых для Basic исчерпан ({BASIC_VOICE_LIMIT}/день).\n\n"
            "Переходи на Pro для безлимитных голосовых сообщений 👇",
            reply_markup=upgrade_inline(),
        )
        return

    await message.bot.send_chat_action(message.chat.id, "typing")

    # Download OGG from Telegram
    file = await message.bot.get_file(message.voice.file_id)
    buf = BytesIO()
    await message.bot.download_file(file.file_path, buf)
    ogg_bytes = buf.getvalue()

    # STT
    try:
        recognized_text, unclear_words = await transcribe(ogg_bytes)
    except Exception as e:
        logger.error(f"STT error: {e}")
        await message.answer("❌ Не удалось распознать речь. Попробуй ещё раз.")
        return

    if not recognized_text:
        await message.answer("🎤 Не удалось распознать. Говори чётче или напиши текстом.")
        return

    # Show recognised text
    await message.answer(f"🎤 <i>{recognized_text}</i>")

    # Pronunciation hints
    if unclear_words:
        lines = "\n".join(f"• <i>{w}</i>" for w in unclear_words[:3])
        await message.answer(f"🔊 <b>Возможные ошибки произношения:</b>\n{lines}")

    # Activity: decay + streak
    events = await process_activity(session, user)
    await log_event(session, user.id, "first_chat")

    # Session timeout check
    now = time.time()
    last_ts = await cs.get_activity(user.id)
    if last_ts and now - last_ts > SESSION_TIMEOUT:
        await cs.reset(user.id)
        await message.answer("🔄 <b>Новый диалог</b> — прошло больше 30 минут.")

    # Build context (shared with text chat)
    context = await cs.get_context(user.id)
    context.append({"role": "user", "content": recognized_text})
    if len(context) > MAX_CONTEXT:
        context.pop(0)

    await message.bot.send_chat_action(message.chat.id, "record_voice")

    use_pro = user.subscription in (SubscriptionPlan.PRO, SubscriptionPlan.PREMIUM) or user.id == ADMIN_ID
    raw_reply = await chat(
        context,
        level=user.level,
        use_pro=use_pro,
        weak_topics=user.weak_topics or [],
        memory=user.memory or {},
    )
    clean_reply, metrics = parse_chat_metrics(raw_reply)
    context.append({"role": "assistant", "content": clean_reply})

    await cs.set_context(user.id, context)
    await cs.set_activity(user.id, now)

    user.voices_today += 1
    level_up, _, xp = await award_chat_xp_scored(session, user, recognized_text, metrics)
    await session.commit()

    # Send text response immediately — don't wait for TTS
    try:
        await message.answer(clean_reply, reply_markup=chat_actions())
    except Exception:
        await message.answer(clean_reply, parse_mode=None, reply_markup=chat_actions())

    notice = format_activity_notice(events)
    if notice:
        await message.answer(notice)
    if level_up:
        await message.answer(f"🎉 <b>Новый уровень {level_up}!</b>")

    # TTS in background — use accent-based voice if set
    tts_voice = tts_voice_for_accent(user.target_accent)

    async def _send_voice() -> None:
        try:
            ogg_out = await tts(tts_text(english_only(clean_reply)), voice=tts_voice)
            if ogg_out:
                try:
                    await message.answer_voice(BufferedInputFile(ogg_out, filename="reply.ogg"))
                except TelegramBadRequest:
                    await message.answer_audio(BufferedInputFile(ogg_out, filename="reply.ogg"))
        except Exception as e:
            logger.error(f"TTS error: {e}")

    asyncio.create_task(_send_voice())

    # Pronunciation scoring in background — Pro/Premium only
    if use_pro:
        _user_id = user.id
        _target_accent = user.target_accent

        async def _send_pronunciation() -> None:
            try:
                logger.info(f"[pronun] starting analysis for user {_user_id}")
                scores = await analyze_pronunciation(ogg_bytes)
                logger.info(f"[pronun] scores={scores}")
                if not scores:
                    logger.warning(f"[pronun] no scores returned for user {_user_id}")
                    return
                await message.answer(format_pronunciation_result(scores, target_accent=_target_accent))
                async with async_session_maker() as db:
                    pronun_user = await db.get(type(user), _user_id)
                    xp_delta = 0
                    if pronun_user:
                        xp_delta = await award_pronunciation_xp(db, pronun_user, scores["overall"])
                    db.add(PronunciationSession(
                        user_id=_user_id,
                        accuracy=scores["accuracy"],
                        fluency=scores["fluency"],
                        overall=scores["overall"],
                        wpm=scores["wpm"],
                        word_count=scores["word_count"],
                        duration=scores["duration"],
                        problem_words=scores["problem_words"],
                    ))
                    await db.commit()
            except Exception as e:
                logger.exception(f"Pronunciation scoring error: {e}")

        asyncio.create_task(_send_pronunciation())
