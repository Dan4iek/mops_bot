import logging
import time

from telegram import Update
from telegram.ext import ContextTypes

from group_memory import (
    fresh_context,
    append_group_turn,
    context_for_gemini,
    seed_after_mops_reply,
)
from media import get_message_media, download_photo, download_video
from gemini_service import generate_text_response, generate_video_response
from sticker_service import send_context_sticker
from profile_store import record_interaction, record_joke



async def group_welcome(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.effective_message
    if not message or not message.new_chat_members:
        return

    if any(member.id == context.bot.id for member in message.new_chat_members):
        await message.reply_text(
            "ГАВ! 🐶 А меня куда это занесло?!\n\n"
            "Всем привет! Я Мопс, местная пушистая знаменитость. 🦴\n\n"
            "Позовите меня словом «мопс» или ответьте на моё сообщение. "
            "На обычные сообщения я не реагирую."
        )


async def group_mops_trigger(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.effective_message
    user = update.effective_user
    if not message or not user or user.is_bot:
        return

    now = time.monotonic()
    chat_id = message.chat_id
    recent_context = list(fresh_context(chat_id, now))

    text = (message.text or message.caption or "").strip()
    mentioned = "мопс" in text.casefold()

    replied_message = message.reply_to_message
    replied_to_mops = (
        replied_message is not None
        and replied_message.from_user is not None
        and replied_message.from_user.id == context.bot.id
    )

    # Without a direct call, keep only a temporary RAM context.
    # This text is NOT sent to Gemini or the owner until Mops is called.
    if not mentioned and not replied_to_mops:
        media_kind, _media_info = get_message_media(message)
        if text:
            append_group_turn(chat_id, "user", f"{user.full_name}: {text}", now)
        elif media_kind:
            append_group_turn(
                chat_id,
                "user",
                f"{user.full_name}: прислал(а) {media_kind} без вызова Мопса.",
                now,
            )
        return

    # Update this user's persistent profile only when Mops is directly called.
    media_kind_now, _media_info_now = get_message_media(message)
    interaction_text = text or (
        f"Отправил(а) {media_kind_now}" if media_kind_now else "Ответил(а) на сообщение Мопса"
    )
    record_interaction(user, interaction_text)

    # Context can include recent user messages AND Mops' previous replies.
    gemini_history = context_for_gemini(recent_context)

    media_message = message
    media_kind, media_info = get_message_media(media_message)
    if media_kind is None and replied_message is not None:
        media_message = replied_message
        media_kind, media_info = get_message_media(media_message)

    if replied_to_mops:
        replied_text = (
            replied_message.text
            or replied_message.caption
            or "(сообщение Мопса без текста)"
        )
        reason = "Пользователь ответил на твоё предыдущее сообщение. Продолжи разговор с учётом контекста."
    else:
        replied_text = ""
        reason = "Пользователь явно позвал тебя словом «мопс»."

    prompt_parts = [
        f"Участник группы {user.full_name} написал: {text or '(без текста)'}",
        f"Причина вызова: {reason}",
    ]
    if replied_text:
        prompt_parts.append(f"Твоё сообщение, на которое ответили: {replied_text}")

    if getattr(media_message, "document", None) and media_kind is None:
        await message.reply_text(
            "Гав! Я пока умею рассматривать фотографии и видео, "
            "а этот файл не распознал как видео. 🐶"
        )
        return

    if media_kind == "photo":
        prompt_parts.append(
            "Рассмотри приложенную фотографию. Опиши только то, что действительно видно; "
            "не угадывай личность человека и не додумывай невидимые детали."
        )
    elif media_kind == "video":
        prompt_parts.append(
            "Посмотри приложенное видео, учти происходящее и звук, если он присутствует. "
            "Не выдумывай события, которых в видео нет."
        )

    prompt_parts.append(
        "Ответь естественно, по делу и в характере Друг Мопс. Обычно хватит 1–3 предложений. "
        "Не повторяй дословно предыдущую шутку и не пересказывай контекст вместо ответа."
    )
    prompt = "\n\n".join(prompt_parts)

    try:
        if media_kind == "photo":
            image_bytes = await download_photo(context, media_message)
            ai_answer, sticker_type, is_joke = await generate_text_response(
                user.id,
                gemini_history,
                prompt,
                image_bytes=image_bytes,
            )
        elif media_kind == "video":
            video_bytes, mime_type, _filename = await download_video(context, media_info)
            ai_answer, sticker_type, is_joke = await generate_video_response(
                user.id,
                prompt,
                video_bytes,
                mime_type,
                history=gemini_history,
            )
        else:
            ai_answer, sticker_type, is_joke = await generate_text_response(
                user.id,
                gemini_history,
                prompt,
            )

        await message.reply_text(ai_answer)

        if is_joke:
            record_joke(user.id, ai_answer)

        # Keep the new call and Mops' response as the next short context.
        # If nobody calls Mops again, this context expires after the TTL.
        current_summary = text or f"отправил(а) {media_kind or 'сообщение без текста'}"
        seed_after_mops_reply(
            chat_id,
            recent_context,
            user.full_name,
            current_summary,
            ai_answer,
        )

        if sticker_type:
            await send_context_sticker(
                context,
                chat_id=chat_id,
                sticker_type=sticker_type,
            )

    except ValueError as error:
        await message.reply_text(f"Гав! {error} 🐶")
    except Exception:
        logging.exception("Ошибка обработки вызванного сообщения в группе")
        await message.reply_text(
            "Гав... Я попытался разобраться, но мой мопсячий мозг завис. 🐶"
        )
