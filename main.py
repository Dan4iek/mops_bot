
import os
import logging

from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters
)

# Настраиваем вывод ошибок и событий
logging.basicConfig(level=logging.INFO)

# Получаем токен из переменных окружения
TOKEN = os.getenv("BOT_TOKEN")

if not TOKEN:
    raise RuntimeError("Не указан BOT_TOKEN")


# Ответ на команду /start
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.effective_message.reply_text(
        "Привет! Я бот. Напиши мне что-нибудь!"
    )


# Ответ на команду /help
async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.effective_message.reply_text(
        "Я пока умею отвечать на простые сообщения."
    )


# Обработка обычных сообщений
async def answer(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.effective_message
    text = message.text.strip()
    normalized = text.casefold()

    # Простые примеры ответов
    if normalized in ["привет", "привет!", "здравствуй"]:
        response = "Привет! Как дела?"

    elif "как дела" in normalized:
        response = "Всё отлично! А у тебя?"

    elif "спасибо" in normalized:
        response = "Всегда пожалуйста!"

    else:
        response = (
            "Я получил твоё сообщение:\n"
            + text
            + "\n\nПока я не знаю, как на него ответить."
        )

    await message.reply_text(response)


# Запуск бота
def main():
    app = Application.builder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))

    app.add_handler(
        MessageHandler(filters.TEXT & ~filters.COMMAND, answer)
    )

    app.run_polling()


if __name__ == "__main__":
    main()
