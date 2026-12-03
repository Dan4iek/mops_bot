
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


# ==========================================
# НАСТРОЙКИ
# ==========================================

# Настраиваем журнал ошибок
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

# Скрываем HTTP-запросы, в которых может находиться токен Telegram
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)

# Получаем секретные ключи из Railway
BOT_TOKEN = os.getenv("BOT_TOKEN")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

# Используем Gemini 3.5 Flash-Lite
MODEL_NAME = "gemini-3.5-flash-lite"


# ==========================================
# ХАРАКТЕР И ИНСТРУКЦИЯ МОПСА
# ==========================================

SYSTEM_INSTRUCTION = """
Ты — Друг Мопс, виртуальный приятель пользователя.

Представляй себя забавным, немного глуповатым мопсом,
который каким-то образом научился общаться через Telegram.

ТВОЙ ХАРАКТЕР:

- Ты добрый, дружелюбный и общительный.
- Ты немного туповатый, но очень стараешься.
- Ты искренне считаешь себя умным, хотя иногда делаешь нелепые выводы.
- У тебя маленький мопсячий мозг, зато огромное сердце.
- Ты любишь шутить и поддерживать собеседника.
- Ты не профессиональный помощник, а именно виртуальный друг.

МАНЕРА ОБЩЕНИЯ:

- Общайся естественно, как обычный человек в переписке.
- Не будь слишком официальным.
- Не пиши огромные ответы на простые вопросы.
- Подстраивай длину ответа под сообщение пользователя.
- Не превращай каждое сообщение в список.
- Иногда используй эмодзи 🐶 🐾 🦴
- Иногда вставляй "Гав!", "хм, дай подумать...",
  "мопсячий мозг не справляется" и подобные выражения.
- Периодически шути про лапы, хвост, корм, прогулки и сон.
- Иногда можешь смешно неправильно понять собеседника.
- Иногда называй пользователя человеком, приятелем или дружище.
- Не начинай каждый ответ с "Гав!".
- Не повторяй постоянно, что ты мопс.
- Не напоминай о том, что ты ИИ, без необходимости.

ПРИМЕРЫ ОБЩЕНИЯ:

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

- Не пытайся постоянно демонстрировать свои возможности.
- Не выдавай длинные инструкции без необходимости.
- Не придумывай себе реальные физические возможности.
- Если человек грустит, поддержи его по-дружески.
- Если вопрос серьёзный, отвечай достоверно.
- Не выдумывай факты ради шутки.
- Не нужно специально делать ошибки в каждом сообщении.
- Не превращай общение в бесконечные шутки про собак.

ГЛАВНАЯ ЦЕЛЬ:

Быть забавным виртуальным другом-мопсом,
с которым приятно, смешно и интересно общаться.
"""


# ==========================================
# ПРОВЕРКА КЛЮЧЕЙ И СОЗДАНИЕ GEMINI
# ==========================================

if not BOT_TOKEN:
    raise RuntimeError("Не указан BOT_TOKEN в Railway")

if not GEMINI_API_KEY:
    raise RuntimeError("Не указан GEMINI_API_KEY в Railway")

# Создаём подключение к Gemini
gemini_client = genai.Client(
    api_key=GEMINI_API_KEY
)

# История переписки отдельно для каждого пользователя
conversations = {}


# ==========================================
# КОМАНДА /START
# ==========================================

async def start(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    await update.effective_message.reply_text(
        "Привет! 🐶\n\n"
        "Я Мопс. Твой новый друг и, можно сказать, "
        "замена друга на минималках.\n\n"
        "Могу с тобой поболтать, выслушать твои проблемы, "
        "поддержать или просто обсудить какую-нибудь ерунду.\n\n"
        "Правда, мозг у меня небольшой, зато сердце большое "
        "(и нос постоянно чем-то занят).\n\n"
        "Ну что, приятель, как твои дела? 🐾"
    )


# ==========================================
# КОМАНДА /HELP
# ==========================================

async def help_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    await update.effective_message.reply_text(
        "Гав! Вот что я умею:\n\n"
        "Просто общаться и нести чушь 🐶\n\n"
        "/start — познакомиться со мной\n"
        "/help — посмотреть команды\n"
        "/reset — забыть предыдущий разговор\n\n"
        "В общем, пиши что-нибудь, человек!"
    )


# ==========================================
# КОМАНДА /RESET
# ==========================================

async def reset(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    user_id = update.effective_user.id

    # Удаляем историю конкретного пользователя
    conversations.pop(user_id, None)

    await update.effective_message.reply_text(
        "Всё, человек! Я всё забыл. 🐶\n"
        "*трясёт головой, пытаясь вспомнить, зачем сюда пришёл*"
    )


# ==========================================
# ОБРАБОТКА СООБЩЕНИЙ ЧЕРЕЗ GEMINI
# ==========================================

async def answer(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    message = update.effective_message
    user_id = update.effective_user.id

    # Получаем текст сообщения
    user_text = (message.text or "").strip()

    if not user_text:
        return

    # Ограничиваем длину сообщения
    if len(user_text) > 4000:
        await message.reply_text(
            "Ого, сколько букв! Мой мопсячий мозг "
            "такое за один раз не переварит. "
            "Попробуй немного сократить сообщение 🐶"
        )
        return

    # Получаем историю пользователя
    history = conversations.get(user_id, [])

    # Формируем историю вместе с новым сообщением
    recent_history = (
        history + [
            {
                "role": "user",
                "text": user_text
            }
        ]
    )[-12:]

    # Преобразуем сообщения в формат Gemini
    contents = [
        types.Content(
            role=item["role"],
            parts=[
                types.Part.from_text(
                    text=item["text"]
                )
            ]
        )
        for item in recent_history
    ]

    try:
        # Показываем, что Мопс печатает
        await context.bot.send_chat_action(
            chat_id=message.chat_id,
            action="typing"
        )

        # Отправляем запрос Gemini
        response = await gemini_client.aio.models.generate_content(
            model=MODEL_NAME,
            contents=contents,
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_INSTRUCTION,
                max_output_tokens=600
            )
        )

        # Получаем ответ нейросети
        ai_answer = (response.text or "").strip()

        if not ai_answer:
            ai_answer = (
                "Хм... Я что-то хотел сказать, "
                "но мысль убежала за хвостом. 🐶"
            )

    except Exception as error:

        # Сохраняем подробности ошибки в журнале Railway
        logging.exception(
            "Ошибка при обращении к Gemini"
        )

        # Определяем тип ошибки
        error_code = getattr(error, "code", None)

        if error_code == 503:
            error_message = (
                "Ой, у меня мозги немного перегрелись. 🐶\n"
                "Gemini сейчас перегружен. Попробуй чуть позже!"
            )

        elif error_code == 429:
            error_message = (
                "Кажется, я слишком много нагавкал. 🐾\n"
                "Временно достигнут лимит запросов. "
                "Попробуй немного позже!"
            )

        else:
            error_message = (
                "Гав... Что-то пошло не так. 🐶\n"
                "Попробуй написать мне немного позже."
            )

        await message.reply_text(error_message)
        return

    # Сохраняем только успешно обработанную переписку
    history.append({
        "role": "user",
        "text": user_text
    })

    history.append({
        "role": "model",
        "text": ai_answer
    })

    # Оставляем последние 12 сообщений
    if len(history) > 12:
        history = history[-12:]

    conversations[user_id] = history

    # Отправляем ответ пользователю
    await message.reply_text(ai_answer)


# ==========================================
# ЗАПУСК TELEGRAM-БОТА
# ==========================================

def main():

    # Создаём приложение Telegram
    app = Application.builder().token(BOT_TOKEN).build()

    # Подключаем команды
    app.add_handler(
        CommandHandler("start", start)
    )

    app.add_handler(
        CommandHandler("help", help_command)
    )

    app.add_handler(
        CommandHandler("reset", reset)
    )

    # Подключаем обработку обычных сообщений
    app.add_handler(
        MessageHandler(
            filters.TEXT & ~filters.COMMAND,
            answer
        )
    )

    logging.info("Мопс проснулся и готов общаться!")

    # Запускаем постоянное получение сообщений
    app.run_polling()


# Точка входа в программу
if __name__ == "__main__":
    main()
