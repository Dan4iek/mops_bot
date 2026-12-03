import logging

from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    filters,
)

from config import BOT_TOKEN
from private_handlers import (
    start,
    help_command,
    reset,
    reply_command,
    answer,
    handle_private_media,
    unknown_command,
)
from group_handlers import group_welcome, group_mops_trigger
from sticker_service import sticker_test


def main():
    app = Application.builder().token(BOT_TOKEN).build()

    # Private commands.
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("reset", reset))
    app.add_handler(CommandHandler("reply", reply_command))
    app.add_handler(CommandHandler("sticker_test", sticker_test))

    # Welcome when Mops is added to a group.
    app.add_handler(
        MessageHandler(
            filters.StatusUpdate.NEW_CHAT_MEMBERS,
            group_welcome,
        )
    )

    # In groups, Mops only answers when called by the word "мопс"
    # or when someone replies to one of Mops' messages.
    app.add_handler(
        MessageHandler(
            filters.ChatType.GROUPS
            & (
                filters.TEXT
                | filters.PHOTO
                | filters.VIDEO
                | filters.VIDEO_NOTE
                | filters.Document.ALL
            )
            & ~filters.COMMAND,
            group_mops_trigger,
        )
    )

    # Private text chat with Gemini.
    app.add_handler(
        MessageHandler(
            filters.ChatType.PRIVATE & filters.TEXT & ~filters.COMMAND,
            answer,
        )
    )

    # Private photos, videos and video documents.
    app.add_handler(
        MessageHandler(
            filters.ChatType.PRIVATE
            & (
                filters.PHOTO
                | filters.VIDEO
                | filters.VIDEO_NOTE
                | filters.Document.ALL
            ),
            handle_private_media,
        )
    )

    # Unknown commands in private chats.
    app.add_handler(
        MessageHandler(
            filters.ChatType.PRIVATE & filters.COMMAND,
            unknown_command,
        )
    )

    logging.info("Мопс проснулся и готов общаться!")
    app.run_polling()


if __name__ == "__main__":
    main()
