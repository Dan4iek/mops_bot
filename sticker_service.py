import logging
import random
import time

from config import (
    ADMIN_ID,
    STICKER_EMOJI_MAP,
    STICKER_SEND_PROBABILITY,
    STICKER_SET_NAME,
)
import state
from state import admin_reply_targets


async def get_stickers_by_type(bot):
    """Load file IDs from the public Telegram sticker set and group by emoji."""
    if state.stickers_by_type is not None:
        return state.stickers_by_type

    if time.monotonic() < state.sticker_retry_after:
        return {"dog": [], "hearts": []}

    try:
        sticker_set = await bot.get_sticker_set(name=STICKER_SET_NAME)
        found = {"dog": [], "hearts": []}
        seen_emojis = set()

        for sticker in sticker_set.stickers:
            emoji = getattr(sticker, "emoji", None)
            if not emoji:
                continue
            seen_emojis.add(emoji)
            for category, accepted in STICKER_EMOJI_MAP.items():
                if emoji in accepted:
                    found[category].append(sticker.file_id)

        state.stickers_by_type = found
        logging.info(
            "Стикеры загружены: dog=%s, hearts=%s, emoji=%s",
            len(found["dog"]),
            len(found["hearts"]),
            ", ".join(sorted(seen_emojis)) if seen_emojis else "не указаны",
        )
        return found

    except Exception:
        logging.exception("Не удалось загрузить набор стикеров %s", STICKER_SET_NAME)
        state.sticker_retry_after = time.monotonic() + 300
        return {"dog": [], "hearts": []}


async def send_context_sticker(
    context,
    chat_id,
    sticker_type,
    admin_user_id=None,
    force=False,
):
    if sticker_type not in STICKER_EMOJI_MAP:
        return False

    if not force and random.random() >= STICKER_SEND_PROBABILITY:
        return False

    choices = await get_stickers_by_type(context.bot)
    available = choices.get(sticker_type, [])
    if not available:
        return False

    sticker_id = random.choice(available)
    try:
        await context.bot.send_sticker(chat_id=chat_id, sticker=sticker_id)

        if admin_user_id is not None and admin_user_id != ADMIN_ID:
            admin_message = await context.bot.send_sticker(
                chat_id=ADMIN_ID,
                sticker=sticker_id,
            )
            admin_reply_targets[admin_message.message_id] = admin_user_id

        return True
    except Exception:
        logging.exception("Не удалось отправить стикер категории %s", sticker_type)
        return False


async def sticker_test(update, context):
    if update.effective_user.id != ADMIN_ID:
        return
    chat_id = update.effective_chat.id
    dog_sent = await send_context_sticker(context, chat_id, "dog", force=True)
    hearts_sent = await send_context_sticker(context, chat_id, "hearts", force=True)
    await update.effective_message.reply_text(
        "Проверка стикеров:\n"
        f"🐶 Собачий: {'отправлен' if dog_sent else 'не найден'}\n"
        f"😍 С сердечками: {'отправлен' if hearts_sent else 'не найден'}\n\n"
        "Если стикер не найден, проверь emoji в настройках набора."
    )
