
import os
import logging

from google import genai
from google.genai import types

from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters
)

# Настраиваем журнал ошибок
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)
# Скрываем HTTP-запросы, содержащие токен Telegram
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)
# Не показываем HTTP-запросы с секретным токеном Telegram
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)
# Получаем секретные ключи из Railway
BOT_TOKEN = os.getenv("BOT_TOKEN")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

# Выбираем модель Gemini
MODEL_NAME = "gemini-3.5-flash-lite"

# Здесь находится инструкция для нейросети.
# Позже мы сможем изменить её под нужный характер бота.
SYSTEM_INSTRUCTION = (
    "Ты дружелюбный помощник в Telegram. "
    "Отвечай на русском языке, если пользователь не использует другой язык. "
    "Пиши понятно, естественно и по существу. "
    "Не выдумывай факты. Если чего-то не знаешь, честно скажи."
)

# Проверяем наличие ключей
if not BOT_TOKEN:
    raise RuntimeError("Не указан BOT_TOKEN")

if not GEMINI_API_KEY:
    raise RuntimeError("Не указан GEMINI_API_KEY")

# Создаём подключение к Gemini
gemini_client = genai.Client(api_key=GEMINI_API_KEY)

# Храним историю отдельно для каждого пользователя
# История находится в оперативной памяти приложения
conversations = {}


# Команда /start
async def start(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    await update.effective_message.reply_text(
        "Привет! Теперь я умею общаться с помощью ИИ.\n"
        "Напиши мне что-нибудь!"
    )


# Команда /help
async def help_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    await update.effective_message.reply_text(
        "Я использую нейросеть Gemini для ответов.\n\n"
        "/start — начать общение\n"
        "/help — помощь\n"
        "/reset — очистить историю диалога"
    )


# Команда /reset
async def reset(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    user_id = update.effective_user.id

    conversations.pop(user_id, None)

    await update.effective_message.reply_text(
        "История нашего разговора очищена!"
    )


# Обработка сообщений через Gemini
async def answer(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    message = update.effective_message
    user_id = update.effective_user.id

    user_text = message.text.strip()

    if not user_text:
        return

    # Ограничиваем длину сообщения
    if len(user_text) > 4000:
        await message.reply_text(
            "Сообщение слишком длинное. Попробуй сократить его."
        )
        return

    # Получаем историю конкретного пользователя
    history = conversations.setdefault(user_id, [])

    # Добавляем новое сообщение пользователя
    history.append({
        "role": "user",
        "text": user_text
    })

    # Отправляем Gemini последние 12 сообщений
    # Это примерно 6 пар вопрос-ответ
    recent_history = history[-12:]

    contents = [
        types.Content(
            role=item["role"],
            parts=[
                types.Part.from_text(text=item["text"])
            ]
        )
        for item in recent_history
    ]

    try:
        # Отправляем запрос нейросети
        response = await gemini_client.aio.models.generate_content(
            model=MODEL_NAME,
            contents=contents,
config=types.GenerateContentConfig(
    system_instruction=SYSTEM_INSTRUCTION,
    max_output_tokens=600
)
            )
        

        ai_answer = (response.text or "").strip()

        if not ai_answer:
            ai_answer = "Не получилось сформировать ответ. Попробуй ещё раз."

    except Exception:
        # Записываем подробности ошибки в журнал Railway
        logging.exception("Ошибка при обращении к Gemini")

        await message.reply_text(
            "Сейчас не удалось получить ответ от нейросети. "
            "Попробуй немного позже."
        )
        return

    # Сохраняем ответ нейросети в истории
    history.append({
        "role": "model",
        "text": ai_answer
    })

    # Ограничиваем размер истории
    if len(history) > 12:
        del history[:-12]

    # Отправляем ответ пользователю
    await message.reply_text(ai_answer)


# Запуск Telegram-бота
def main():
    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("reset", reset))

    app.add_handler(
        MessageHandler(
            filters.TEXT & ~filters.COMMAND,
            answer
        )
    )

    logging.info("Telegram-бот запускается...")

    app.run_polling()


if __name__ == "__main__":
    main()
