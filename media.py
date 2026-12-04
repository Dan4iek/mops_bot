import os

from config import (
    MAX_TELEGRAM_FILE_BYTES,
    VIDEO_EXTENSION_TO_MIME,
    VIDEO_MIME_TYPES,
)


def _get_video_info(message):
    """Return video metadata for Telegram video or video-as-document messages."""
    video = getattr(message, "video", None)
    video_note = getattr(message, "video_note", None)
    animation = getattr(message, "animation", None)
    sticker = getattr(message, "sticker", None)
    document = getattr(message, "document", None)

    if video:
        file_obj = video
        filename = getattr(video, "file_name", None)
        mime_type = getattr(video, "mime_type", None) or "video/mp4"
    elif video_note:
        file_obj = video_note
        filename = "video_note.mp4"
        mime_type = "video/mp4"
    elif animation:
        # Telegram commonly sends GIF animations as MP4 video files.
        file_obj = animation
        filename = getattr(animation, "file_name", None) or "animation.mp4"
        mime_type = getattr(animation, "mime_type", None) or "video/mp4"
    elif sticker and getattr(sticker, "is_video", False):
        # Video stickers are usually WEBM and can be handled like short clips.
        file_obj = sticker
        filename = "video_sticker.webm"
        mime_type = "video/webm"
    elif document:
        # Telegram represents ordinary documents and videos in the same
        # Message.document field. Only classify it as video when MIME or
        # extension actually says video; otherwise let document_reader handle it.
        filename = getattr(document, "file_name", None)
        mime_type = getattr(document, "mime_type", None)
        extension = os.path.splitext(filename or "")[1].lower()
        detected_mime = mime_type if mime_type in VIDEO_MIME_TYPES else VIDEO_EXTENSION_TO_MIME.get(extension)
        if detected_mime not in VIDEO_MIME_TYPES:
            return None
        file_obj = document
        mime_type = detected_mime
    else:
        return None

    extension = os.path.splitext(filename or "")[1].lower()
    if mime_type not in VIDEO_MIME_TYPES:
        mime_type = VIDEO_EXTENSION_TO_MIME.get(extension, mime_type)

    if mime_type not in VIDEO_MIME_TYPES:
        return {
            "file_id": file_obj.file_id,
            "file_size": getattr(file_obj, "file_size", None),
            "mime_type": None,
            "filename": filename,
        }

    extension = extension or _extension_for_mime(mime_type)
    return {
        "file_id": file_obj.file_id,
        "file_size": getattr(file_obj, "file_size", None),
        "mime_type": mime_type,
        "filename": filename or f"telegram_video{extension}",
    }


def _extension_for_mime(mime_type):
    for extension, mapped_mime in VIDEO_EXTENSION_TO_MIME.items():
        if mapped_mime == mime_type:
            return extension
    return ".mp4"


def get_message_media(message):
    """Return ('photo'|'video', metadata) or (None, None)."""
    if getattr(message, "photo", None):
        photo = message.photo[-1]
        return "photo", {
            "file_id": photo.file_id,
            "file_size": getattr(photo, "file_size", None),
        }

    video_info = _get_video_info(message)
    if video_info:
        return "video", video_info

    return None, None


async def _download_file(context, file_id, declared_size=None):
    if declared_size is not None and declared_size > MAX_TELEGRAM_FILE_BYTES:
        raise ValueError(
            "Файл больше 19 МБ. Telegram Bot API не позволяет боту скачать такие файлы."
        )

    telegram_file = await context.bot.get_file(file_id)
    data = await telegram_file.download_as_bytearray()
    result = bytes(data)

    if len(result) > MAX_TELEGRAM_FILE_BYTES:
        raise ValueError(
            "Файл больше 19 МБ. Отправь, пожалуйста, более короткое или сжатое видео."
        )

    return result


async def download_photo(context, message):
    if not getattr(message, "photo", None):
        raise ValueError("В сообщении нет фотографии")
    photo = message.photo[-1]
    return await _download_file(
        context,
        photo.file_id,
        getattr(photo, "file_size", None),
    )


async def download_video(context, video_info):
    if not video_info or not video_info.get("mime_type"):
        raise ValueError(
            "Не удалось определить формат видео. Поддерживаются MP4, MOV, MPEG, AVI, FLV, MPG, WEBM, WMV и 3GPP."
        )
    data = await _download_file(
        context,
        video_info["file_id"],
        video_info.get("file_size"),
    )
    return data, video_info["mime_type"], video_info.get("filename") or "video.mp4"
