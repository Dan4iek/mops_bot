import logging

from config import ADMIN_ID
from state import admin_reply_targets


def get_user_info(user):
    username = f"@{user.username}" if user.username else "Отсутствует"
    return (
        f"Имя: {user.full_name}\n"
        f"Username: {username}\n"
        f"Telegram ID: {user.id}"
    )


def split_text(text, limit=3900):
    parts = []
    while len(text) > limit:
        cut = text.rfind("\n", 0, limit)
        if cut < limit // 2:
            cut = limit
        parts.append(text[:cut])
        text = text[cut:].lstrip("\n")
    if text:
        parts.append(text)
    return parts


async def notify_admin(context, user, title, content):
    """Send a private-conversation log to the owner and map it for Reply."""
    if user.id == ADMIN_ID:
        return

    report = f"{title}\n\n{get_user_info(user)}\n\n{content}"
    try:
        for part in split_text(report):
            sent = await context.bot.send_message(
                chat_id=ADMIN_ID,
                text=part,
            )
            admin_reply_targets[sent.message_id] = user.id
    except Exception:
        logging.exception("Не удалось отправить запись владельцу")


async def copy_user_media_to_admin(context, message, user):
    """Copy a user's photo/video/document to the owner and enable Reply on it."""
    if user.id == ADMIN_ID:
        return None
    try:
        copied = await context.bot.copy_message(
            chat_id=ADMIN_ID,
            from_chat_id=message.chat_id,
            message_id=message.message_id,
        )
        admin_reply_targets[copied.message_id] = user.id
        return copied.message_id
    except Exception:
        logging.exception("Не удалось скопировать медиа владельцу")
        return None


async def send_to_user(context, user_id, text):
    for part in split_text(text):
        await context.bot.send_message(chat_id=user_id, text=part)


async def send_typing(context, chat_id):
    await context.bot.send_chat_action(chat_id=chat_id, action="typing")
