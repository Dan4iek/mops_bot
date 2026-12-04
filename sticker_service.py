import logging
import random
import time

from config import (
    ADMIN_ID,
    STICKER_EMOJI_MAP,
    STICKER_SEND_PROBABILITY,
    SAD_STICKER_SEND_PROBABILITY,
    STICKER_SET_NAMES,
)
import state
from state import admin_reply_targets


async def get_stickers_by_type(bot):
    """Load file IDs from all configured public sticker sets, grouped by emoji."""
    categories_by_set = {}
    for category, set_name in STICKER_SET_NAMES.items():
        categories_by_set.setdefault(set_name, []).append(category)

    for set_name, categories in categories_by_set.items():
        # If all categories from this set are cached, do not request it again.
        if all(category in state.stickers_by_type for category in categories):
            continue

        retry_after = state.sticker_retry_after.get(set_name, 0.0)
        if time.monotonic() < retry_after:
            for category in categories:
                state.stickers_by_type.setdefault(category, [])
            continue

        try:
            sticker_set = await bot.get_sticker_set(name=set_name)
            found = {category: [] for category in categories}
            seen_emojis = set()

            all_sticker_ids = []
            for sticker in sticker_set.stickers:
                emoji = getattr(sticker, "emoji", None) or ""
                if emoji:
                    seen_emojis.add(emoji)
                all_sticker_ids.append(sticker.file_id)

                # Telegram may attach variation selectors or additional emoji
                # to the sticker metadata. Use substring matching as well.
                for category in categories:
                    wanted = STICKER_EMOJI_MAP.get(category, set())
                    if emoji in wanted or any(item in emoji for item in wanted):
                        found[category].append(sticker.file_id)

            # Some packs do not expose emoji metadata for every sticker.
            # The user's myttcore pack is dedicated to the sad reaction, so
            # fall back to its contents rather than silently never sending one.
            if "sad" in categories and not found.get("sad") and all_sticker_ids:
                found["sad"] = all_sticker_ids
                logging.warning(
                    "В myttcore нет emoji-меток 😔; использую стикеры набора как fallback"
                )

            state.stickers_by_type.update(found)
            logging.info(
                "Стикеры загружены: set=%s, %s, emoji=%s",
                set_name,
                ", ".join(f"{category}={len(found[category])}" for category in categories),
                ", ".join(sorted(seen_emojis)) if seen_emojis else "не указаны",
            )

        except Exception:
            logging.exception("Не удалось загрузить набор стикеров %s", set_name)
            state.sticker_retry_after[set_name] = time.monotonic() + 300
            for category in categories:
                state.stickers_by_type.setdefault(category, [])

    return state.stickers_by_type


async def send_context_sticker(
    context,
    chat_id,
    sticker_type,
    admin_user_id=None,
    force=False,
):
    if sticker_type not in STICKER_EMOJI_MAP:
        return False

    # Ordinary reactions remain occasional; the sad sticker is much more
    # likely after a direct insult, as requested by the bot owner.
    probability = (
        SAD_STICKER_SEND_PROBABILITY
        if sticker_type == "sad"
        else STICKER_SEND_PROBABILITY
    )
    if not force and random.random() >= probability:
        return False

    choices = await get_stickers_by_type(context.bot)
    available = choices.get(sticker_type, [])
    if not available:
        logging.warning(
            "Для категории %s не найдено стикеров. Проверь emoji в наборе %s",
            sticker_type,
            STICKER_SET_NAMES.get(sticker_type),
        )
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
    results = []
    for category, label in (
        ("dog", "🐶 Собачий"),
        ("hearts", "😍 С сердечками"),
        ("sad", "😔 Грустный"),
    ):
        sent = await send_context_sticker(
            context,
            chat_id,
            category,
            force=True,
        )
        results.append(f"{label}: {'отправлен' if sent else 'не найден'}")

    await update.effective_message.reply_text(
        "Проверка стикеров:\n"
        + "\n".join(results)
        + "\n\nГрустный стикер берётся из набора myttcore по emoji 😔. "
        "Если он не найден, проверь emoji у стикера в наборе."
    )
