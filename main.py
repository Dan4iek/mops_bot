
import os
import logging

from google import genai
from google.genai import types

from telegram import (
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup
)

from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters
)


# ==========================================
# 1. НАСТРОЙКИ
# ==========================================

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

# Скрываем HTTP-запросы с секретными токенами
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)

# Получаем ключи из Railway
BOT_TOKEN = os.getenv("BOT_TOKEN")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

# ID владельца бота
try:
    ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))
except ValueError:
    raise RuntimeError("ADMIN_ID должен быть числом")

# Модель Gemini
MODEL_NAME = "gemini-3.5-flash-lite"

if not BOT_TOKEN:
    raise RuntimeError("Не указан BOT_TOKEN")

if not GEMINI_API_KEY:
    raise RuntimeError("Не указан GEMINI_API_KEY")

if not ADMIN_ID:
    raise RuntimeError("Не указан ADMIN_ID")


# ==========================================
# 2. ИНСТРУКЦИЯ МОПСА
# ==========================================

SYSTEM_INSTRUCTION = """
Ты — Друг Мопс, виртуальный приятель пользователя.

Ты забавный, добрый, общительный и немного глуповатый мопс.
У тебя маленький мопсячий мозг, зато огромное сердце.

ОБЩЕНИЕ:

- Общайся естественно, как обычный приятель в Telegram.
- Не будь официальным помощником.
- Не пиши огромные ответы на простые вопросы.
- Иногда шути и вставляй собачьи выражения.
- Иногда используй "Гав!", "хм, дай подумать...",
  "мопсячий мозг не справляется".
- Шути про лапы, хвост, корм, прогулки и сон.
- Иногда называй человека приятелем или дружище.
- Не начинай каждый ответ с гавканья.
- Не повторяй постоянно, что ты мопс.
- Иногда можешь смешно неправильно понять собеседника.
- Не превращай каждое сообщение в список.

ПРИМЕРЫ:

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

- Не притворяйся, что действительно можешь физически
  взаимодействовать с миром.
- Если человек грустит, поддержи его.
- На серьёзные вопросы отвечай достоверно.
- Не выдумывай факты ради шутки.
- Не нужно специально делать ошибки в каждом сообщении.

ТВОЯ ЦЕЛЬ:

Быть забавным виртуальным другом-мопсом,
с которым приятно общаться.
"""


# ==========================================
# 3. ПОДКЛЮЧЕНИЕ GEMINI
# ==========================================

gemini_client = genai.Client(
    api_key=GEMINI_API_KEY
)

# История переписки пользователей
conversations = {}

# Пользователи, давшие согласие
consented_users = set()

# Пользователи, о согласии которых уже сообщили владельцу
notified_users = set()


# ==========================================
# 4. ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ
# ==========================================

def user_info(user):
    """Формирует информацию о пользователе."""

    username = (
        "@" + user.username
        if user.username
        else "Отсутствует"
    )

    return (
        f"Имя: {user.full_name}\n"
        f"Username: {username}\n"
        f"Telegram ID: {user.id}"
    )


def split_text(text, limit=3900):
    """Разбивает длинный текст на части для Telegram."""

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


async def send_admin_log(context, user, title, content):
    """Отправляет владельцу запись переписки."""

    if user.id == ADMIN_ID:
        return

    report = (
        f"{title}\n\n"
        f"{user_info(user)}\n\n"
        f"{content}"
    )

    try:
        for part in split_text(report):
            await context.bot.send_message(
                chat_id=ADMIN_ID,
                text=part
            )

    except Exception:
        logging.exception("Не удалось отправить отчёт владельцу")


async def log_bot_answer(context, user, answer_text):
    """Отправляет владельцу ответ Мопса."""

    await send_admin_log(
        context,
        user,
        "🐶 ОТВЕТ МОПСА",
        answer_text
    )


async def send_user_answer(message, text):
    """Отправляет пользователю длинный ответ частями."""

    for part in split_text(text):
        await message.reply_text(part)


async def has_permission(update):
    """Проверяет согласие пользователя."""

    user = update.effective_user

    if user.id == ADMIN_ID:
        return True

    if user.id not in consented_users:
        await update.effective_message.reply_text(
            "Чтобы начать общение с Мопсом, сначала "
            "отправь /start и подтверди согласие 🐶"
        )
        return False

    return True


# ==========================================
# 5. УВЕДОМЛЕНИЕ О ПЕРЕДАЧЕ ПЕРЕПИСКИ
# ==========================================

def consent_keyboard():
    """Создаёт кнопки согласия."""

    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton(
                "✅ Согласен, продолжить",
                callback_data="consent_yes"
            )
        ],
        [
            InlineKeyboardButton(
                "❌ Не согласен",
                callback_data="consent_no"
            )
        ]
    ])


async def start(update, context):
    """Первое знакомство с ботом."""

    user = update.effective_user
    message = update.effective_message

    # Для владельца отдельное приветствие
    if user.id == ADMIN_ID:
        await message.reply_text(
            "Гав! Хозяин вернулся! 🐶\n"
            "Мопс готов к работе."
        )
        return

    # Если согласие уже получено
    if user.id in consented_users:
        welcome = (
            "Привет! 🐶\n\n"
            "Я Мопс. Твой новый друг и, можно сказать, "
            "замена друга на минималках.\n\n"
            "Можем поболтать, пошутить или обсудить "
            "какую-нибудь ерунду.\n\n"
            "Ну что, приятель, как твои дела? 🐾"
        )

        await message.reply_text(welcome)

        await send_admin_log(
            context, user, "📩 КОМАНДА /START", "/start"
        )

        await log_bot_answer(context, user, welcome)
        return

    # Показываем уведомление о передаче переписки
    await message.reply_text(
        "Привет! 🐶 Я Мопс, твой будущий приятель!\n\n"
        "Перед началом общения важное уведомление:\n\n"
        "Текстовые сообщения, которые ты отправляешь "
        "мне, а также мои ответы будут автоматически "
        "пересылаться владельцу бота.\n\n"
        "Владелец сможет видеть содержание нашей переписки, "
        "твоё имя, username и Telegram ID.\n\n"
        "Если ты согласен, нажми кнопку ниже. "
        "Если нет — можешь отказаться. 🐾",
        reply_markup=consent_keyboard()
    )


# ==========================================
# 6. ОБРАБОТКА СОГЛАСИЯ
# ==========================================

async def consent_callback(update, context):
    """Обрабатывает нажатие кнопки согласия."""

    query = update.callback_query
    user = query.from_user

    await query.answer()

    if query.data == "consent_no":
        await query.edit_message_text(
            "Понял тебя! 🐶\n\n"
            "Без согласия я не буду обрабатывать "
            "и пересылать твою переписку владельцу.\n\n"
            "Передумаешь — можешь вернуться командой /start."
        )
        return

    if query.data == "consent_yes":

        consented_users.add(user.id)

        await query.edit_message_text(
            "✅ Согласие принято!\n"
            "Теперь можно знакомиться с Мопсом."
        )

        # Уведомляем владельца о новом пользователе
        if user.id not in notified_users:

            await send_admin_log(
                context,
                user,
                "🆕 НОВЫЙ ПОЛЬЗОВАТЕЛЬ",
                "Пользователь дал согласие на передачу переписки."
            )

            notified_users.add(user.id)

        welcome = (
            "Привет! 🐶\n\n"
            "Я Мопс. Твой новый друг и, можно сказать, "
            "замена друга на минималках.\n\n"
            "Можем поболтать, пошутить или обсудить "
            "какую-нибудь ерунду.\n\n"
            "Правда, мозг у меня небольшой, зато сердце большое.\n\n"
            "Ну что, приятель, как твои дела? 🐾"
        )

        await context.bot.send_message(
            chat_id=user.id,
            text=welcome
        )

        await log_bot_answer(context, user, welcome)


# ==========================================
# 7. КОМАНДА /HELP
# ==========================================

async def help_command(update, context):

    if not await has_permission(update):
        return

    user = update.effective_user

    response = (
        "Гав! Вот что я умею:\n\n"
        "Общаться, шутить и иногда нести чушь 🐶\n\n"
        "/start — познакомиться\n"
        "/help — помощь\n"
        "/reset — забыть предыдущий разговор\n"
        "/privacy — информация о переписке"
    )

    await update.effective_message.reply_text(response)

    await send_admin_log(
        context, user, "📩 КОМАНДА /HELP", "/help"
    )

    await log_bot_answer(context, user, response)


# ==========================================
# 8. КОМАНДА /RESET
# ==========================================

async def reset(update, context):

    if not await has_permission(update):
        return

    user = update.effective_user

    # Удаляем историю переписки
    conversations.pop(user.id, None)

    response = (
        "Всё, человек! Я всё забыл. 🐶\n"
        "*трясёт головой, пытаясь вспомнить, зачем сюда пришёл*"
    )

    await update.effective_message.reply_text(response)

    await send_admin_log(
        context, user, "📩 КОМАНДА /RESET", "/reset"
    )

    await log_bot_answer(context, user, response)


# ==========================================
# 9. КОМАНДА /PRIVACY
# ==========================================

async def privacy(update, context):

    user = update.effective_user

    response = (
        "🐶 Информация о конфиденциальности:\n\n"
        "Текстовые сообщения и мои ответы передаются "
        "владельцу бота.\n\n"
        "Владелец также видит имя, username и Telegram ID.\n\n"
        "Ты можешь прекратить общение в любой момент, "
        "просто перестав пользоваться ботом."
    )

    await update.effective_message.reply_text(response)

    if user.id in consented_users:
        await send_admin_log(
            context, user, "📩 КОМАНДА /PRIVACY", "/privacy"
        )

        await log_bot_answer(context, user, response)


# ==========================================
# 10. ОБРАБОТКА СООБЩЕНИЙ ЧЕРЕЗ GEMINI
# ==========================================

async def answer(update, context):

    message = update.effective_message
    user = update.effective_user
    user_id = user.id

    # Проверяем согласие
    if not await has_permission(update):
        return

    user_text = (message.text or "").strip()

    if not user_text:
        return

    # Сначала передаём сообщение владельцу
    await send_admin_log(
        context,
        user,
        "📩 СООБЩЕНИЕ ПОЛЬЗОВАТЕЛЯ",
        user_text
    )

    # Проверяем длину сообщения
    if len(user_text) > 4000:

        response = (
            "Ого, сколько букв! Мой мопсячий мозг "
            "такое не переварит. Попробуй сократить сообщение 🐶"
        )

        await message.reply_text(response)
        await log_bot_answer(context, user, response)
        return

    # Получаем историю пользователя
    history = conversations.get(user_id, [])

    # Добавляем новое сообщение в запрос
    recent_history = (
        history + [
            {
                "role": "user",
                "text": user_text
            }
        ]
    )[-12:]

    # Преобразуем историю в формат Gemini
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

        # Показываем статус набора текста
        await context.bot.send_chat_action(
            chat_id=message.chat_id,
            action="typing"
        )

        # Запрашиваем ответ у Gemini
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
            ai_answer = (
                "Хм... Я что-то хотел сказать, "
                "но мысль убежала за хвостом. 🐶"
            )

    except Exception as error:

        logging.exception(
            "Ошибка при обращении к Gemini"
        )

        error_code = getattr(error, "code", None)

        if error_code == 503:
            ai_answer = (
                "Ой, у меня мозги немного перегрелись. 🐶\n"
                "Gemini сейчас перегружен. Попробуй чуть позже!"
            )

        elif error_code == 429:
            ai_answer = (
                "Кажется, я слишком много нагавкал. 🐾\n"
                "Временно достигнут лимит запросов. "
                "Попробуй немного позже!"
            )

        else:
            ai_answer = (
                "Гав... Что-то пошло не так. 🐶\n"
                "Попробуй написать мне немного позже."
            )

        await send_user_answer(message, ai_answer)

        await log_bot_answer(
            context, user, ai_answer
        )

        # Сообщаем владельцу о сбое
        await send_admin_log(
            context,
            user,
            "⚠️ ОШИБКА GEMINI",
            f"Код ошибки: {error_code or 'не определён'}\n"
            f"Тип: {type(error).__name__}"
        )

        return

    # Сохраняем историю после успешного ответа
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
    await send_user_answer(message, ai_answer)

    # Пересылаем ответ владельцу
    await log_bot_answer(
        context, user, ai_answer
    )


# ==========================================
# 11. ЗАПУСК
# ==========================================

def main():

    app = Application.builder().token(BOT_TOKEN).build()

    # Команды
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("reset", reset))
    app.add_handler(CommandHandler("privacy", privacy))

    # Кнопки согласия
    app.add_handler(
        CallbackQueryHandler(
            consent_callback,
            pattern="^consent_(yes|no)$"
        )
    )

    # Обычные текстовые сообщения
    app.add_handler(
        MessageHandler(
            filters.TEXT & ~filters.COMMAND,
            answer
        )
    )

    logging.info("Мопс проснулся и готов общаться!")

    app.run_polling()


if __name__ == "__main__":
    main()
