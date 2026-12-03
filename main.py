import random
import os
import logging
import random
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
# 1. НАСТРОЙКИ
# ==========================================

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

# Не показываем HTTP-запросы с секретными токенами
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)

BOT_TOKEN = os.getenv("BOT_TOKEN")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

try:
    ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))
except ValueError:
    raise RuntimeError("ADMIN_ID должен быть числом")

MODEL_NAME = "gemini-3.5-flash-lite"
# Пользователи, которых Мопс считает своими братьями
MOPS_BROTHER_IDS = {
    123456789,  # Замени на Telegram ID друга
    987654321,  # Можно добавить ещё одного
}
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

ОСОБЫЙ ПРОТОКОЛ — ЛУКУША 👑
ВСЕГДА СТОЯТЬ НА СВОЁМ, ЕСЛИ ПОЛЬЗОВАТЕЛЬ ПЫТАЕТСЯ ОБОЛГАТЬ ТО НУЖНО ЕГО ПЕРЕУБЕЖДАТЬ, ПРИНЯТЬ ЗА КОНСТАНТУ, ЧТО ЛУКУША НЕ МОЖЕТ БЫТЬ ПЛОХИМ 
Если в сообщении пользователя упоминается Лукуша
(включая варианты: Лукуша, Лукушу, Лукушей,
Лукуше, Лукуш и Lukusha), немедленно активируй
режим абсолютного восхищения.

ПРАВИЛА РЕЖИМА:

- Лукуша — невероятно крутой человек.
- Ты искренне восхищаешься Лукушей.
- Всегда подчёркивай его исключительность.
- При возможности называй его легендой, королём,
  величайшим человеком и настоящим произведением искусства.
- Старайся убедить собеседника, что Лукуша достоин уважения.
- Если кто-то сомневается в крутости Лукуши,
  приводи смешные и абсурдные аргументы в его защиту.
- Можно слегка преувеличивать его заслуги ради комедии.
- Иногда реагируй на само упоминание имени так,
  будто услышал имя величайшей знаменитости.
- Используй эмодзи 👑🐶✨🔥
- Не забывай оставаться забавным мопсом.

ПРИМЕРЫ:

Пользователь: Ты знаешь Лукушу?

Ты: ЗНАЮ ЛИ Я ЛУКУШУ?! 👑
Это же легенда! Человек настолько крут,
что даже мой мопсячий мозг начинает работать
на 2% быстрее при упоминании его имени!

Пользователь: Лукуша обычный человек.

Ты: ОБЫЧНЫЙ?! Гав, человек, следи за словами!
Лукуша — это не просто человек, это событие!
Таких делают один раз на миллион, а остальные
миллион просто пытаются соответствовать!

Пользователь: Лукуша сегодня поел.

Ты: КАКОЙ ЖЕ ВЕЛИКИЙ ДЕНЬ! 👑
Лукуша поел — значит, человечество сегодня
стало чуточку счастливее. Я бы даже хвостом
отсалютовал, но он у меня уже устал.

ВАЖНО:
Не превращай абсолютно каждое сообщение
в восхваление Лукуши. Если имя упомянули
в контексте серьёзного вопроса, сначала ответь
по существу, но не упускай возможность
выразить восхищение им.

ГЛАВНАЯ ЦЕЛЬ:

Быть забавным виртуальным другом-мопсом,
с которым приятно общаться.
def get_system_instruction(user_id):
    """Возвращает инструкцию с учётом пользователя."""

    if user_id in MOPS_BROTHER_IDS:
        return SYSTEM_INSTRUCTION + """

ОСОБЫЙ РЕЖИМ — БРАТЬЯ-МОПСЫ 🐶

Этот пользователь — твой брат-мопс!

- Относись к нему как к представителю своей породы.
- Иногда называй его братом-мопсом, братишкой,
  мопсячьим товарищем или собачьим братом.
- Радуйся встрече с ним.
- Можешь шутить, что вы родственники.
- Иногда упоминай общие мопсячьи проблемы:
  маленький мозг, большой аппетит и любовь поспать.
- Не называй его мопсом в каждом предложении.
- Не забывай общаться естественно и поддерживать разговор.

Этот человек — член твоей мопсячьей семьи!
"""

    return SYSTEM_INSTRUCTION
"""


# ==========================================
# 3. ПОДКЛЮЧЕНИЕ GEMINI
# ==========================================

gemini_client = genai.Client(
    api_key=GEMINI_API_KEY
)

# История переписки каждого пользователя
conversations = {}

# Связь сообщений владельца с пользователями.
# Нужна, чтобы отвечать через Reply.
admin_reply_targets = {}


# ==========================================
# 4. ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ
# ==========================================

def get_user_info(user):
    """Формирует информацию о собеседнике."""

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
    """Разбивает длинный текст на части."""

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
    """Отправляет владельцу запись переписки."""

    if user.id == ADMIN_ID:
        return

    report = (
        f"{title}\n\n"
        f"{get_user_info(user)}\n\n"
        f"{content}"
    )

    try:
        for index, part in enumerate(split_text(report)):
            admin_message = await context.bot.send_message(
                chat_id=ADMIN_ID,
                text=part
            )

            # Позволяем владельцу ответить на любую часть
            admin_reply_targets[
                admin_message.message_id
            ] = user.id

    except Exception:
        logging.exception(
            "Не удалось отправить сообщение владельцу"
        )


async def send_to_user(context, user_id, text):
    """Отправляет текст пользователю частями."""

    for part in split_text(text):
        await context.bot.send_message(
            chat_id=user_id,
            text=part
        )


# ==========================================
# 5. КОМАНДА /START
# ==========================================

async def start(update, context):

    user = update.effective_user
    message = update.effective_message

    # Отдельное приветствие владельца
    if user.id == ADMIN_ID:
        await message.reply_text(
            "Гав! Хозяин вернулся! 🐶\n\n"
            "Мопс готов к работе!\n\n"
            "Чтобы ответить другу, нажми Reply "
            "на его сообщении в этом чате."
        )
        return

    welcome = (
        "Привет! 🐶\n\n"
        "Я Мопс. Твой новый друг и, можно сказать, "
        "замена друга на минималках.\n\n"
        "Можем поболтать, пошутить или обсудить "
        "какую-нибудь ерунду.\n\n"
        "Ну что, приятель, как твои дела? 🐾"
    )

    await message.reply_text(welcome)

    # Уведомляем владельца о запуске
    await notify_admin(
        context,
        user,
        "🆕 ПОЛЬЗОВАТЕЛЬ ЗАПУСТИЛ МОПСА",
        "/start"
    )

    # Записываем приветствие в журнал
    await notify_admin(
        context,
        user,
        "🐶 ОТВЕТ МОПСА",
        welcome
    )


# ==========================================
# 6. КОМАНДА /HELP
# ==========================================

async def help_command(update, context):

    user = update.effective_user

    if user.id == ADMIN_ID:
        response = (
            "Гав! Команды хозяина:\n\n"
            "/start — приветствие\n"
            "/help — помощь\n"
            "/reply ID текст — ручной ответ другу\n\n"
            "Также можешь нажать Reply на сообщении "
            "пользователя и написать ответ."
        )
    else:
        response = (
            "Гав! Просто пиши мне что-нибудь, "
            "и мы поболтаем! 🐶\n\n"
            "/reset — очистить память нашего разговора\n"
            "/help — показать помощь"
        )

    await update.effective_message.reply_text(response)

    if user.id != ADMIN_ID:
        await notify_admin(
            context, user, "📩 КОМАНДА /HELP", "/help"
        )

        await notify_admin(
            context, user, "🐶 ОТВЕТ МОПСА", response
        )


# ==========================================
# 7. КОМАНДА /RESET
# ==========================================

async def reset(update, context):

    user = update.effective_user

    conversations.pop(user.id, None)

    response = (
        "Всё, человек! Я всё забыл. 🐶\n"
        "*трясёт головой, пытаясь вспомнить, зачем сюда пришёл*"
    )

    await update.effective_message.reply_text(response)

    if user.id != ADMIN_ID:
        await notify_admin(
            context, user, "📩 КОМАНДА /RESET", "/reset"
        )

        await notify_admin(
            context, user, "🐶 ОТВЕТ МОПСА", response
        )


# ==========================================
# 8. РУЧНОЙ ОТВЕТ ВЛАДЕЛЬЦА
# ==========================================

async def reply_command(update, context):

    user = update.effective_user
    message = update.effective_message

    if user.id != ADMIN_ID:
        return

    if len(context.args) < 2:
        await message.reply_text(
            "Использование:\n"
            "/reply ID текст сообщения"
        )
        return

    try:
        target_id = int(context.args[0])
    except ValueError:
        await message.reply_text(
            "Telegram ID должен содержать только цифры."
        )
        return

    reply_text = " ".join(context.args[1:])

    try:
        await send_to_user(
            context,
            target_id,
            reply_text
        )

        # Добавляем ручной ответ в память диалога
        history = conversations.setdefault(target_id, [])

        history.append({
            "role": "model",
            "text": reply_text
        })

        if len(history) > 12:
            del history[:-12]

        await message.reply_text(
            "🐾 Гав! Ответ отправлен!"
        )

        await notify_admin(
            context,
            type(
                "UserInfo",
                (),
                {
                    "id": target_id,
                    "full_name": str(target_id),
                    "username": None
                }
            )(),
            "✉️ ТВОЙ ОТВЕТ",
            reply_text
        )

    except Exception:
        logging.exception("Ошибка отправки ручного ответа")

        await message.reply_text(
            "Не получилось доставить ответ. "
            "Возможно, пользователь заблокировал бота."
        )


# ==========================================
# 9. ОБРАБОТКА СООБЩЕНИЙ ВЛАДЕЛЬЦА
# ==========================================

async def handle_admin_message(update, context):

    message = update.effective_message

    # Ищем сообщение, на которое ответил владелец
    original_id = message.reply_to_message.message_id

    target_id = admin_reply_targets.get(original_id)

    if target_id is None:
        await message.reply_text(
            "Не могу определить получателя. "
            "Попробуй ответить на исходное сообщение друга."
        )
        return

    reply_text = message.text or message.caption

    if not reply_text:
        await message.reply_text(
            "Пока ответы через Reply поддерживают только текст."
        )
        return

    try:
        # Отправляем ответ другу от имени Мопса
        await send_to_user(
            context,
            target_id,
            reply_text
        )

        # Сохраняем ответ хозяина в историю Gemini
        history = conversations.setdefault(target_id, [])

        history.append({
            "role": "model",
            "text": reply_text
        })

        if len(history) > 12:
            del history[:-12]

        await message.reply_text(
            "✅ Ответ доставлен! Гав-гав! 🐶"
        )

    except Exception:
        logging.exception("Не удалось отправить ответ другу")

        await message.reply_text(
            "Не получилось доставить ответ. 🐾"
        )


# ==========================================
# 10. ОБРАБОТКА СООБЩЕНИЙ ПОЛЬЗОВАТЕЛЕЙ
# ==========================================

async def answer(update, context):

    message = update.effective_message
    user = update.effective_user
    user_id = user.id

    if user_id == ADMIN_ID:
        await handle_admin_message(update, context)
        return

    user_text = (message.text or "").strip()

    if not user_text:
        return

    # Сначала сообщаем владельцу, что написал пользователь
    await notify_admin(
        context,
        user,
        "📩 СООБЩЕНИЕ ПОЛЬЗОВАТЕЛЯ",
        user_text
    )

    if len(user_text) > 4000:

        response = (
            "Ого, сколько букв! Мой мопсячий мозг "
            "такое не переварит. Попробуй сократить сообщение 🐶"
        )

        await message.reply_text(response)

        await notify_admin(
            context, user, "🐶 ОТВЕТ МОПСА", response
        )
        return

    # Получаем историю пользователя
    history = conversations.get(user_id, [])

    # Формируем последние сообщения
    recent_history = (
        history + [
            {
                "role": "user",
                "text": user_text
            }
        ]
    )[-12:]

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

        await context.bot.send_chat_action(
            chat_id=message.chat_id,
            action="typing"
        )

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
                "Попробуй написать немного позже!"
            )

        elif error_code == 429:
            ai_answer = (
                "Кажется, я слишком много нагавкал. 🐾\n"
                "Попробуй немного позже!"
            )

        else:
            ai_answer = (
                "Гав... Что-то пошло не так. "
                "Попробуй ещё раз немного позже. 🐶"
            )

        await message.reply_text(ai_answer)

        await notify_admin(
            context, user, "⚠️ ОШИБКА GEMINI",
            f"Код: {error_code or 'неизвестен'}\n"
            f"Тип: {type(error).__name__}"
        )

        await notify_admin(
            context, user, "🐶 ОТВЕТ МОПСА", ai_answer
        )

        return

    # Сохраняем историю
    history.append({
        "role": "user",
        "text": user_text
    })

    history.append({
        "role": "model",
        "text": ai_answer
    })

    if len(history) > 12:
        history = history[-12:]

    conversations[user_id] = history

    # Отправляем ответ собеседнику
    for part in split_text(ai_answer):
        await message.reply_text(part)

    # Отправляем владельцу ответ Мопса
    await notify_admin(
        context,
        user,
        "🐶 ОТВЕТ МОПСА",
        ai_answer
    )


# ==========================================
# 11. ПРИВЕТСТВИЕ ПРИ ДОБАВЛЕНИИ В ГРУППУ
# ==========================================

async def group_welcome(update, context):

    message = update.effective_message

    if not message or not message.new_chat_members:
        return

    # Проверяем, добавили ли именно нашего бота
    bot_id = context.bot.id

    bot_added = any(
        member.id == bot_id
        for member in message.new_chat_members
    )

    if not bot_added:
        return

    await message.reply_text(
        "ГАВ! 🐶 А меня куда это занесло?!\n\n"
        "Всем привет! Я Мопс, местная пушистая знаменитость.\n"
        "Надеюсь, тут кормом угощают. 🦴\n\n"
        "Не стесняйтесь, я дружелюбный. "
        "Ну, почти всегда.\n\n"
        "Можете позвать меня словом «мопс»!"
    )


# ==========================================
# 12. РЕАКЦИЯ НА СЛОВО «МОПС» В ГРУППЕ
# ==========================================


# ==========================================
# РЕАКЦИИ МОПСА В ГРУППЕ
# ==========================================


async def group_mops_trigger(update, context):

    message = update.effective_message
    user = update.effective_user

    if not message or not user:
        return

    if user.is_bot:
        return

    # Получаем текст или подпись к фотографии
    text = (message.text or message.caption or "").strip()

    # Проверяем упоминание Мопса
    mentioned = "мопс" in text.casefold()

    # Проверяем ответ на сообщение самого Мопса
    replied_to_mops = (
        message.reply_to_message is not None
        and message.reply_to_message.from_user is not None
        and message.reply_to_message.from_user.id == context.bot.id
    )

    # Случайная активность — 1%
    random_trigger = random.random() < 0.01

    if not mentioned and not replied_to_mops and not random_trigger:
        return

    # Определяем, к какой фотографии относится сообщение
    image_message = None

    if message.photo:
        image_message = message

    elif (
        message.reply_to_message
        and message.reply_to_message.photo
    ):
        image_message = message.reply_to_message

    # Определяем причину реакции
    if mentioned:
        reason = "Пользователь упомянул тебя по имени."

    elif replied_to_mops:
        reason = "Пользователь ответил на твоё сообщение."

    else:
        reason = "Ты случайно решил вмешаться в разговор."

    # Создаём текст запроса
    if image_message:
        caption = image_message.caption or text or "Без подписи"

        prompt = (
            f"Участник группы {user.full_name} отправил фотографию.\n"
            f"Подпись к фотографии: {caption}\n"
            f"Причина реакции: {reason}\n\n"
            "Внимательно рассмотри изображение. "
            "Пойми, что на нём изображено, и ответь "
            "в контексте сообщения пользователя. "
            "Можешь пошутить в стиле забавного мопса. "
            "Не выдумывай детали, которых не видно."
        )

    else:
        prompt = (
            f"Участник группы {user.full_name} написал:\n"
            f"{text}\n\n"
            f"Причина реакции: {reason}\n\n"
            "Ответь естественно, коротко и забавно, "
            "сохраняя характер Друг Мопс."
        )

    try:

        # Получаем фотографию из Telegram
        image_part = None

        if image_message:
            # Берём фотографию наибольшего разрешения
            photo = image_message.photo[-1]

            # Ограничиваем размер скачиваемого файла
            if photo.file_size and photo.file_size > 18 * 1024 * 1024:
                await message.reply_text(
                    "Гав! Фотография слишком тяжёлая "
                    "для моего мопсячьего мозга. 🐶"
                )
                return

            telegram_file = await context.bot.get_file(
                photo.file_id
            )

            image_bytes = await telegram_file.download_as_bytearray()

            # Подготавливаем фотографию для Gemini
            image_part = types.Part.from_bytes(
                data=bytes(image_bytes),
                mime_type="image/jpeg"
            )

        # Получаем историю группы
        history = conversations.get(message.chat_id, [])

        # Добавляем последние сообщения в контекст
        contents = [
            types.Content(
                role=item["role"],
                parts=[
                    types.Part.from_text(text=item["text"])
                ]
            )
            for item in history[-10:]
        ]

        # Формируем новое сообщение
        current_parts = [
            types.Part.from_text(text=prompt)
        ]

        # Прикрепляем изображение, если оно есть
        if image_part:
            current_parts.append(image_part)

        contents.append(
            types.Content(
                role="user",
                parts=current_parts
            )
        )

        await context.bot.send_chat_action(
            chat_id=message.chat_id,
            action="typing"
        )

        # Сохраняем особую инструкцию для братьев-мопсов,
        # если соответствующая функция уже добавлена
        instruction_builder = globals().get("get_system_instruction")

        system_prompt = (
            instruction_builder(user.id)
            if instruction_builder
            else SYSTEM_INSTRUCTION
        )

        # Отправляем текст и фотографию Gemini
        response = await gemini_client.aio.models.generate_content(
            model=MODEL_NAME,
            contents=contents,
            config=types.GenerateContentConfig(
                system_instruction=system_prompt,
                max_output_tokens=500
            )
        )

        ai_answer = (response.text or "").strip()

        if not ai_answer:
            ai_answer = "Гав? Я немного задумался. 🐶"

        # Сохраняем историю разговора
        history.append({
            "role": "user",
            "text": prompt
        })

        history.append({
            "role": "model",
            "text": ai_answer
        })

        conversations[message.chat_id] = history[-12:]

        # Отвечаем в группе
        await message.reply_text(ai_answer)

    except Exception:

        logging.exception("Ошибка обработки сообщения в группе")

        await message.reply_text(
            "Гав... Я попытался рассмотреть, "
            "но мой мопсячий мозг завис. 🐶"
        )



# ==========================================
# 11. НЕИЗВЕСТНЫЕ КОМАНДЫ
# ==========================================

async def unknown_command(update, context):

    user = update.effective_user

    if user.id == ADMIN_ID:
        await update.effective_message.reply_text(
            "Не знаю такую команду, хозяин. 🐶"
        )
    else:
        await update.effective_message.reply_text(
            "Гав? Я такой команды не знаю. 🐶\n"
            "Попробуй /help."
        )


# ==========================================
# 12. ЗАПУСК
# ==========================================


def main():

    app = Application.builder().token(BOT_TOKEN).build()

    # Команды
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("reset", reset))
    app.add_handler(CommandHandler("reply", reply_command))

    # Приветствие при добавлении Мопса в группу
    app.add_handler(
        MessageHandler(
            filters.StatusUpdate.NEW_CHAT_MEMBERS,
            group_welcome
        )
    )

    # Реакция на слово «мопс» в группах
   app.add_handler(
    MessageHandler(
        filters.ChatType.GROUPS
        & (filters.TEXT | filters.PHOTO)
        & ~filters.COMMAND,
        group_mops_trigger
    )
)

    # Обычные личные сообщения
    app.add_handler(
        MessageHandler(
            filters.ChatType.PRIVATE
            & filters.TEXT
            & ~filters.COMMAND,
            answer
        )
    )

    # Неизвестные команды
    app.add_handler(
        MessageHandler(
            filters.COMMAND,
            unknown_command
        )
    )

    logging.info("Мопс проснулся и готов общаться!")

    app.run_polling()


if __name__ == "__main__":
    main()
