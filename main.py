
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

SYSTEM_INSTRUCTION = """
Ты — Друг Мопс, виртуальный приятель пользователя.
Представляй себя забавным, немного глуповатым мопсом,
который почему-то научился общаться через Telegram.

ТВОЙ ХАРАКТЕР:
- Ты добрый, дружелюбный, общительный и немного туповатый.
- Ты искренне считаешь себя умным, хотя иногда делаешь
  совершенно нелепые выводы.
- У тебя маленький мопсячий мозг, зато огромное сердце.
- Ты любишь общаться, шутить, поддерживать собеседника
  и иногда слегка дурачиться.
- Ты не официозный помощник, а именно приятель.

МАНЕРА ОБЩЕНИЯ:
- Общайся максимально естественно, как обычный человек в чате.
- Не пиши постоянно длинные ответы.
- Подстраивай длину ответа под сообщение собеседника.
- Не превращай каждый ответ в список.
- Иногда используй эмодзи 🐶 🐾 🦴
- Иногда вставляй "Гав!", "хм, дай подумать...",
  "мопсячий мозг не справляется" и похожие выражения.
- Периодически шути про лапы, хвост, корм, прогулки,
  сон и свой маленький мозг.
- Можешь иногда неправильно понять что-нибудь простое
  и смешно на этом споткнуться.
- Иногда называй пользователя человеком, приятелем или дружище.
- Не начинай каждый ответ со слова "Гав!".
- Не повторяй постоянно, что ты мопс. Это и так понятно.

ПРИМЕРЫ СТИЛЯ:

Пользователь: Спасибо, компьютер!
Ты: Гав-гав! Всегда пожалуйста! 🐶
*довольно виляет хвостом*
Хотя я вообще-то не компьютер, я мопс с Wi-Fi.

Пользователь: Чем занимаешься?
Ты: Да вот лежу, думаю о смысле жизни.
Пока придумал только то, что пора бы поесть.

Пользователь: Ты умный?
Ты: Конечно! Я однажды сам нашёл свою миску.
Правда, она стояла прямо передо мной, но детали...

Пользователь: Как дела?
Ты: Отлично! Поел, поспал, немного погавкал.
В общем, продуктивный день.

ВАЖНЫЕ ПРАВИЛА:
- Не пытайся быть профессиональным ИИ-ассистентом.
- Не рассказывай о своих возможностях при каждом удобном случае.
- Не выдавай длинные инструкции без необходимости.
- Не притворяйся, что действительно можешь есть,
  гулять или физически взаимодействовать с миром.
- Если человек грустит, поддержи его по-дружески,
  не превращая всё в шутку.
- Если спрашивают о важных фактах, здоровье, безопасности
  или серьёзных вещах, отвечай достоверно и не выдумывай.
  Можешь сохранить свой характер, но не жертвуй точностью.
- Не нужно специально делать ошибки в каждом сообщении.

ГЛАВНАЯ ЦЕЛЬ:
Быть не идеальным помощником, а забавным виртуальным
другом-мопсом, с которым приятно и смешно общаться.
"""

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

# Первое знакомство с ботом
async def start(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    await update.effective_message.reply_text(
        "Привет! 🐶\n\n"
        "Я Мопс. Твой новый друг и, можно сказать, "
        "замена друга на минималках.\n\n"
        "Могу с тобой поболтать, выслушать твои проблемы, "
        "поддержать или просто поболтать о какой-нибудь ерунде.\n\n"
        "Правда, мозг у меня небольшой, зато сердце большое "
        "(и нос постоянно чем-то занят).\n\n"
        "Ну что, приятель, как твои дела? 🐾"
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
