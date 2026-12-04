import logging

from telegram import Update
from telegram.ext import ContextTypes

from config import ADMIN_ID
from state import admin_reply_targets
from utils import (
    copy_user_media_to_admin,
    notify_admin,
    send_to_user,
    split_text,
)
from media import get_message_media, download_photo, download_video
from gemini_service import generate_text_response, generate_video_response
from sticker_service import send_context_sticker, sticker_test
from profile_store import (
    append_assistant_message,
    append_conversation_turns,
    clear_conversation,
    ensure_profile,
    forget_user,
    format_profile_report,
    load_conversation,
    record_interaction,
    record_joke,
    set_nickname,
)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_chat.type != "private":
        return

    user = update.effective_user
    message = update.effective_message
    ensure_profile(user.id, user.username or "", user.full_name)

    if user.id == ADMIN_ID:
        await message.reply_text(
            "Гав! Хозяин вернулся! 🐶\n\n"
            "Мопс готов к работе. Чтобы ответить другу, нажми Reply "
            "на уведомлении о его сообщении.\n\n"
            "/mopsinfo ID — посмотреть профиль человека\n"
            "/nickname ID имя — задать прозвище"
        )
        return

    welcome = (
        "Привет! 🐶\n\n"
        "Я Мопс. Твой новый друг и, можно сказать, замена друга на минималках.\n\n"
        "Можем поболтать, пошутить или обсудить какую-нибудь ерунду.\n\n"
        "Ну что, приятель, как твои дела? 🐾"
    )
    await message.reply_text(welcome)
    await notify_admin(context, user, "🆕 ПОЛЬЗОВАТЕЛЬ ЗАПУСТИЛ МОПСА", "/start")
    await notify_admin(context, user, "🐶 ОТВЕТ МОПСА", welcome)


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_chat.type != "private":
        return

    user = update.effective_user
    if user.id == ADMIN_ID:
        response = (
            "Гав! Команды хозяина:\n\n"
            "/start — приветствие\n"
            "/help — помощь\n"
            "/reply ID текст — ручной ответ другу\n"
            "/mopsinfo ID — посмотреть память о пользователе\n"
            "/nickname ID имя — задать прозвище\n"
            "/sticker_test — проверить все три стикера\n"
            "/privacy — посмотреть, какие данные обрабатываются\n\n"
            "Также можно нажать Reply на уведомлении о сообщении друга."
        )
    else:
        response = (
            "Гав! Просто пиши мне что-нибудь, и мы поболтаем! 🐶\n\n"
            "/reset — очистить историю недавнего разговора\n"
            "/myprofile — посмотреть, что Мопс обо мне запомнил\n"
            "/nickname Имя — выбрать прозвище\n"
            "/forget — удалить сохранённую память о тебе\n"
            "/privacy — узнать о данных и памяти\n"
            "/help — показать помощь"
        )

    await update.effective_message.reply_text(response)
    if user.id != ADMIN_ID:
        await notify_admin(context, user, "📩 КОМАНДА /HELP", "/help")
        await notify_admin(context, user, "🐶 ОТВЕТ МОПСА", response)


async def privacy_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_chat.type != "private":
        return

    user = update.effective_user
    response = (
        "🐾 Коротко о данных: владелец бота может видеть твою личную переписку "
        "и отвечать от имени Мопса. Сообщения и запрошенные фото/видео также "
        "передаются Gemini для генерации ответа.\n\n"
        "Мопс хранит профиль, прозвище, темы разговоров, уровень дружбы, "
        "настроение, недавние шутки и последние 12 реплик.\n\n"
        "/reset — удалить историю диалога, сохранив профиль.\n"
        "/forget — удалить профиль и локальную историю. Копии, уже отправленные "
        "в Telegram владельца, эта команда не удаляет."
    )
    await update.effective_message.reply_text(response)

    if user.id != ADMIN_ID:
        await notify_admin(context, user, "📩 КОМАНДА /PRIVACY", "/privacy")


async def reset(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_chat.type != "private":
        return

    user = update.effective_user
    clear_conversation(user.id)
    response = (
        "Всё, человек! Я забыл последние реплики нашего разговора. 🐶\n"
        "Но твоё имя, прозвище и уровень нашей дружбы останутся!"
    )
    await update.effective_message.reply_text(response)

    if user.id != ADMIN_ID:
        await notify_admin(context, user, "📩 КОМАНДА /RESET", "/reset")
        await notify_admin(context, user, "🐶 ОТВЕТ МОПСА", response)


async def forget_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_chat.type != "private":
        return
    user = update.effective_user
    forget_user(user.id)
    response = (
        "Гав... Я удалил сохранённую память о тебе: историю, темы, "
        "прозвище, настроение и уровень дружбы. 🐾\n\n"
        "Если продолжим общаться, Мопс начнёт знакомство заново. "
        "Сообщения, которые уже были доставлены владельцу в Telegram, "
        "этой командой не удаляются."
    )
    await update.effective_message.reply_text(response)


async def nickname_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_chat.type != "private":
        return

    user = update.effective_user
    args = context.args

    if user.id == ADMIN_ID:
        if len(args) < 2:
            await update.effective_message.reply_text(
                "Использование для хозяина:\n/nickname TELEGRAM_ID новое_имя"
            )
            return
        try:
            target_id = int(args[0])
        except ValueError:
            await update.effective_message.reply_text("Telegram ID должен быть числом.")
            return
        nickname = " ".join(args[1:])[:30]
        set_nickname(target_id, nickname)
        await update.effective_message.reply_text(
            f"Гав! Теперь для пользователя {target_id} прозвище — «{nickname}». 🐶"
        )
        return

    if not args:
        await update.effective_message.reply_text(
            "Напиши /nickname и своё прозвище. Например: /nickname Лёша"
        )
        return

    nickname = " ".join(args)[:30]
    set_nickname(user.id, nickname)
    await update.effective_message.reply_text(
        f"Запомнил! Буду звать тебя «{nickname}». 🐾"
    )
    await notify_admin(context, user, "🏷 ПОЛЬЗОВАТЕЛЬ ВЫБРАЛ ПРОЗВИЩЕ", nickname)


async def myprofile_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_chat.type != "private":
        return
    user = update.effective_user
    await update.effective_message.reply_text(format_profile_report(user.id))


async def mopsinfo_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_chat.type != "private" or update.effective_user.id != ADMIN_ID:
        return
    if not context.args:
        await update.effective_message.reply_text("Использование: /mopsinfo TELEGRAM_ID")
        return
    try:
        target_id = int(context.args[0])
    except ValueError:
        await update.effective_message.reply_text("Telegram ID должен быть числом.")
        return
    await update.effective_message.reply_text(format_profile_report(target_id))


async def reply_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_chat.type != "private" or update.effective_user.id != ADMIN_ID:
        return

    message = update.effective_message
    if len(context.args) < 2:
        await message.reply_text("Использование:\n/reply ID текст сообщения")
        return

    try:
        target_id = int(context.args[0])
    except ValueError:
        await message.reply_text("Telegram ID должен содержать только цифры.")
        return

    reply_text = " ".join(context.args[1:])
    try:
        await send_to_user(context, target_id, reply_text)
        append_assistant_message(target_id, reply_text)
        await message.reply_text("🐾 Гав! Ответ отправлен!")
    except Exception:
        logging.exception("Ошибка отправки ручного ответа")
        await message.reply_text("Не получилось доставить ответ. Возможно, пользователь заблокировал бота.")


async def handle_admin_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.effective_message

    if not message.reply_to_message:
        await message.reply_text(
            "Хозяин, нажми Reply на уведомлении о сообщении друга, "
            "чтобы ответить ему через Мопса. 🐶"
        )
        return

    target_id = admin_reply_targets.get(message.reply_to_message.message_id)
    if target_id is None:
        await message.reply_text(
            "Не могу определить получателя. Ответь именно на уведомление Мопса."
        )
        return

    reply_text = message.text or message.caption
    if not reply_text:
        await message.reply_text("Пока через Reply поддерживаются текстовые ответы.")
        return

    try:
        await send_to_user(context, target_id, reply_text)
        append_assistant_message(target_id, reply_text)
        await message.reply_text("✅ Ответ доставлен! Гав-гав! 🐶")
    except Exception:
        logging.exception("Не удалось отправить ответ другу")
        await message.reply_text("Не получилось доставить ответ. 🐾")


async def answer(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.effective_message
    user = update.effective_user

    if user.id == ADMIN_ID:
        await handle_admin_message(update, context)
        return

    user_text = (message.text or "").strip()
    if not user_text:
        return

    if len(user_text) > 4000:
        await message.reply_text(
            "Ого, сколько букв! Мой мопсячий мозг такое не переварит. Попробуй сократить сообщение 🐶"
        )
        return

    record_interaction(user, user_text)
    await notify_admin(context, user, "📩 СООБЩЕНИЕ ПОЛЬЗОВАТЕЛЯ", user_text)

    history = load_conversation(user.id)
    try:
        ai_answer, sticker_type, is_joke = await generate_text_response(
            user.id,
            history,
            user_text,
        )
    except Exception as error:
        logging.exception("Ошибка при обращении к Gemini")
        error_code = getattr(error, "code", None)
        if error_code == 503:
            ai_answer = "Ой, у меня мозги немного перегрелись. 🐶 Попробуй чуть позже!"
        elif error_code == 429:
            ai_answer = "Кажется, я слишком много нагавкал. 🐾 Попробуй позже!"
        else:
            ai_answer = "Гав... Что-то пошло не так. Попробуй ещё раз немного позже. 🐶"
        await message.reply_text(ai_answer)
        await notify_admin(context, user, "⚠️ ОШИБКА GEMINI", f"Код: {error_code or 'неизвестен'}\nТип: {type(error).__name__}")
        await notify_admin(context, user, "🐶 ОТВЕТ МОПСА", ai_answer)
        return

    append_conversation_turns(user.id, user_text, ai_answer)
    if is_joke:
        record_joke(user.id, ai_answer)

    for part in split_text(ai_answer):
        await message.reply_text(part)
    await notify_admin(context, user, "🐶 ОТВЕТ МОПСА", ai_answer)

    if sticker_type:
        await send_context_sticker(
            context,
            chat_id=message.chat_id,
            sticker_type=sticker_type,
            admin_user_id=user.id,
        )


async def handle_private_media(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Analyze a private photo/video sent directly to Mops."""
    message = update.effective_message
    user = update.effective_user

    if user.id == ADMIN_ID:
        await message.reply_text("Хозяин, медиа от тебя пока не анализирую. Ответь текстом через Reply на друга. 🐶")
        return

    media_kind, media_info = get_message_media(message)
    caption = (message.caption or "").strip()

    if media_kind is None:
        await message.reply_text("Пока я умею анализировать фотографии и видео. 🐶")
        return

    description = caption or ("Пользователь прислал фотографию." if media_kind == "photo" else "Пользователь прислал видео.")
    record_interaction(user, caption or description)
    await notify_admin(context, user, "📩 МЕДИА ОТ ПОЛЬЗОВАТЕЛЯ", description)
    await copy_user_media_to_admin(context, message, user)

    prompt = (
        f"Пользователь {user.full_name} прислал {'фотографию' if media_kind == 'photo' else 'видео'}.\n"
        f"Подпись: {caption or 'Без подписи'}.\n"
        "Рассмотри медиа и ответь естественно, как Друг Мопс. "
        "Не выдумывай детали, которых не видно или не слышно."
    )
    history = load_conversation(user.id)

    try:
        if media_kind == "photo":
            image_bytes = await download_photo(context, message)
            ai_answer, sticker_type, is_joke = await generate_text_response(
                user.id,
                history,
                prompt,
                image_bytes=image_bytes,
            )
        else:
            video_bytes, mime_type, _filename = await download_video(context, media_info)
            ai_answer, sticker_type, is_joke = await generate_video_response(
                user.id,
                prompt,
                video_bytes,
                mime_type,
                history=history,
            )
    except ValueError as error:
        ai_answer = str(error)
        await message.reply_text(ai_answer)
        await notify_admin(context, user, "⚠️ НЕ УДАЛОСЬ ОБРАБОТАТЬ МЕДИА", ai_answer)
        return
    except Exception as error:
        logging.exception("Ошибка анализа медиа в личном чате")
        error_code = getattr(error, "code", None)
        ai_answer = (
            "Мой мопсячий мозг не смог разобрать это видео. 🐶 Попробуй ещё раз или отправь файл покороче."
            if media_kind == "video"
            else "Я не смог рассмотреть эту фотографию. 🐶 Попробуй ещё раз."
        )
        await message.reply_text(ai_answer)
        await notify_admin(context, user, "⚠️ ОШИБКА АНАЛИЗА МЕДИА", f"Код: {error_code or 'неизвестен'}\n{type(error).__name__}")
        return

    append_conversation_turns(user.id, prompt, ai_answer)
    if is_joke:
        record_joke(user.id, ai_answer)

    for part in split_text(ai_answer):
        await message.reply_text(part)
    await notify_admin(context, user, "🐶 ОТВЕТ МОПСА", ai_answer)

    if sticker_type:
        await send_context_sticker(
            context,
            chat_id=message.chat_id,
            sticker_type=sticker_type,
            admin_user_id=user.id,
        )


async def unknown_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_chat.type != "private":
        return
    user = update.effective_user
    if user.id == ADMIN_ID:
        await update.effective_message.reply_text("Не знаю такую команду, хозяин. 🐶")
    else:
        await update.effective_message.reply_text("Гав? Я такой команды не знаю. 🐶\nПопробуй /help.")
