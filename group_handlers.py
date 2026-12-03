import logging
import time

from telegram import Update
from telegram.ext import ContextTypes

from config import GROUP_CONTEXT_LIMIT, GROUP_CONTEXT_TTL_SECONDS
from state import group_context
from media import get_message_media, download_photo, download_video
from gemini_service import generate_text_response, generate_video_response
from sticker_service import send_context_sticker
from profile_store import record_interaction, record_joke


def _fresh_context(chat_id, now):
    saved = group_context.get(chat_id, [])
    fresh = [item for item in saved if now - item["time"] <= GROUP_CONTEXT_TTL_SECONDS]
    if fresh:
        group_context[chat_id] = fresh[-GROUP_CONTEXT_LIMIT:]
    else:
        group_context.pop(chat_id, None)
    return group_context.get(chat_id, [])


async def group_welcome(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.effective_message
    if not message or not message.new_chat_members:
        return

    if any(member.id == context.bot.id for member in message.new_chat_members):
        await message.reply_text(
            "ГАВ! 🐶 А меня куда это занесло?!\n\n"
            "Всем привет! Я Мопс, местная пушистая знаменитость. 🦴\n\n"
            "Позовите меня словом «мопс» или ответьте на моё сообщение, "
            "и я подключусь к разговору!\n\n"
            "Когда меня вызывают, я передаю вызванное сообщение и до 10 "
            "недавних реплик группы в Google Gemini, чтобы понять контекст. "
            "Обычные сообщения без вызова не отправляю Gemini и владельцу "
            "и храню их только временно в памяти до 2 минут."
        )


async def group_mops_trigger(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.effective_message
    user = update.effective_user
    if not message or not user or user.is_bot:
        return

    now = time.monotonic()
    chat_id = message.chat_id
    recent_context = _fresh_context(chat_id, now)

    text = (message.text or message.caption or "").strip()
    mentioned = "мопс" in text.casefold()

    replied_message = message.reply_to_message
    replied_to_mops = (
        replied_message is not None
        and replied_message.from_user is not None
        and replied_message.from_user.id == context.bot.id
    )

    # Messages without a call are kept only briefly in group RAM context.
    # They are not sent to Gemini or the owner and are deleted after 120 seconds.
    if not mentioned and not replied_to_mops:
        if text:
            recent_context.append({
                "time": now,
                "text": f"{user.full_name}: {text[:1000]}",
            })
        else:
            media_kind, _media_info = get_message_media(message)
            if media_kind:
                recent_context.append({
                    "time": now,
                    "text": f"{user.full_name}: отправил(а) {media_kind} без вызова Мопса.",
                })
        group_context[chat_id] = recent_context[-GROUP_CONTEXT_LIMIT:]
        return

    # Update the per-person profile only when Mops is directly called.
    media_kind_now, _media_info_now = get_message_media(message)
    interaction_text = text or (
        f"Отправил(а) {media_kind_now}" if media_kind_now else "Ответил(а) на сообщение Мопса"
    )
    record_interaction(user, interaction_text)

    # Capture recent group messages, then clear temporary context.
    context_lines = [item["text"] for item in recent_context[-GROUP_CONTEXT_LIMIT:]]
    group_context.pop(chat_id, None)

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
        reason = "Пользователь ответил на твоё сообщение. Ответь на его реплику."
    else:
        replied_text = ""
        reason = "Пользователь явно позвал тебя словом «мопс»."

    prompt_parts = [
        f"Участник группы {user.full_name} написал: {text or '(без текста)'}",
        f"Причина вызова: {reason}",
    ]
    if replied_text:
        prompt_parts.append(f"Сообщение Мопса, на которое ответили: {replied_text}")

    if getattr(media_message, "document", None) and media_kind is None:
        await message.reply_text(
            "Гав! Я пока умею рассматривать фотографии и видео, "
            "а этот файл не распознал как видео. 🐶"
        )
        return

    if context_lines:
        prompt_parts.append(
            "Последние реплики группы для краткого контекста:\n" + "\n".join(context_lines)
        )

    if media_kind == "photo":
        prompt_parts.append(
            "Внимательно рассмотри приложенную фотографию. Опиши только то, что действительно видно."
        )
    elif media_kind == "video":
        prompt_parts.append(
            "Посмотри приложенное видео, учти происходящее и звук, если он присутствует. "
            "Не выдумывай события, которых в видео нет."
        )

    prompt_parts.append(
        "Ответь естественно, коротко и забавно как Друг Мопс. "
        "Не объясняй, почему решил ответить."
    )
    prompt = "\n\n".join(prompt_parts)

    try:
        if media_kind == "photo":
            image_bytes = await download_photo(context, media_message)
            ai_answer, sticker_type, is_joke = await generate_text_response(
                user.id,
                [],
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
            )
        else:
            ai_answer, sticker_type, is_joke = await generate_text_response(
                user.id,
                [],
                prompt,
            )

        await message.reply_text(ai_answer)

        if is_joke:
            record_joke(user.id, ai_answer)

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
