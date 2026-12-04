import logging

from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    filters,
)

from config import BOT_TOKEN
from profile_store import init_database
from private_handlers import (
    start,
    help_command,
    privacy_command,
    reset,
    forget_command,
    nickname_command,
    myprofile_command,
    mopsinfo_command,
    reply_command,
    answer,
    handle_private_media,
    unknown_command,
)
from group_handlers import group_welcome, group_mops_trigger
from sticker_service import sticker_test


def main():
    # Initialize persistent SQLite memory before polling starts.
    init_database()

    app = Application.builder().token(BOT_TOKEN).build()

    # Private commands.
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("privacy", privacy_command))
    app.add_handler(CommandHandler("reset", reset))
    app.add_handler(CommandHandler("forget", forget_command))
    app.add_handler(CommandHandler("nickname", nickname_command))
    app.add_handler(CommandHandler("myprofile", myprofile_command))
    app.add_handler(CommandHandler("mopsinfo", mopsinfo_command))
    app.add_handler(CommandHandler("reply", reply_command))
    app.add_handler(CommandHandler("sticker_test", sticker_test))

    # Welcome when Mops is added to a group.
    app.add_handler(
        MessageHandler(
            filters.StatusUpdate.NEW_CHAT_MEMBERS,
            group_welcome,
        )
    )

    # All non-command group messages pass through the lightweight trigger filter.
    # Uncalled messages stay in short-lived RAM context only.
    app.add_handler(
        MessageHandler(
            filters.ChatType.GROUPS & ~filters.COMMAND,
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

    # Any non-text private attachment is checked by the media handler.
    # It currently analyzes photos, videos, video notes and Telegram MP4 animations.
    app.add_handler(
        MessageHandler(
            filters.ChatType.PRIVATE & ~filters.TEXT & ~filters.COMMAND,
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
