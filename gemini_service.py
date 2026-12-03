import asyncio
import logging
import os
import tempfile
import time

from google import genai
from google.genai import types

from config import (
    GEMINI_API_KEY,
    MODEL_NAME,
    MAX_VIDEO_PROCESSING_SECONDS,
    get_system_instruction,
)


gemini_client = genai.Client(api_key=GEMINI_API_KEY)


def extract_sticker_marker(text):
    markers = {
        "[[MOPS_STICKER_DOG]]": "dog",
        "[[MOPS_STICKER_HEARTS]]": "hearts",
    }
    selected = None
    for marker, category in markers.items():
        if marker in text:
            if selected is None:
                selected = category
            text = text.replace(marker, "")
    return text.strip(), selected


async def generate_text_response(user_id, history, prompt, image_bytes=None):
    """Generate text or image-aware reply using the existing generateContent API."""
    recent_history = list(history[-12:])
    parts = [types.Part.from_text(text=prompt)]
    if image_bytes is not None:
        parts.append(
            types.Part.from_bytes(
                data=image_bytes,
                mime_type="image/jpeg",
            )
        )

    contents = [
        types.Content(
            role=item["role"],
            parts=[types.Part.from_text(text=item["text"])],
        )
        for item in recent_history
    ]
    contents.append(types.Content(role="user", parts=parts))

    response = await gemini_client.aio.models.generate_content(
        model=MODEL_NAME,
        contents=contents,
        config=types.GenerateContentConfig(
            system_instruction=get_system_instruction(user_id),
            max_output_tokens=600,
        ),
    )

    answer = (response.text or "").strip()
    if not answer:
        answer = "Хм... Я что-то хотел сказать, но мысль убежала за хвостом. 🐶"
    return extract_sticker_marker(answer)


def _file_state_name(file_info):
    state = getattr(file_info, "state", None)
    if state is None:
        return ""
    return str(getattr(state, "name", state)).split(".")[-1].upper()


def _mime_extension(mime_type):
    return {
        "video/mp4": ".mp4",
        "video/mpeg": ".mpeg",
        "video/mov": ".mov",
        "video/avi": ".avi",
        "video/x-flv": ".flv",
        "video/mpg": ".mpg",
        "video/webm": ".webm",
        "video/wmv": ".wmv",
        "video/3gpp": ".3gp",
    }.get(mime_type, ".mp4")


async def generate_video_response(user_id, prompt, video_bytes, mime_type):
    """Upload a Telegram video to Gemini Files API, analyze it, then delete it."""
    temp_path = None
    uploaded_file = None

    try:
        with tempfile.NamedTemporaryFile(
            mode="wb",
            suffix=_mime_extension(mime_type),
            delete=False,
        ) as temp_file:
            temp_file.write(video_bytes)
            temp_path = temp_file.name

        upload_config = types.UploadFileConfig(
            display_name="mops-telegram-video",
            mime_type=mime_type,
        )

        # Files.upload/get/delete are synchronous in the Python SDK;
        # run them in a worker thread so Telegram polling stays responsive.
        uploaded_file = await asyncio.to_thread(
            gemini_client.files.upload,
            file=temp_path,
            config=upload_config,
        )

        deadline = time.monotonic() + MAX_VIDEO_PROCESSING_SECONDS
        state_name = _file_state_name(uploaded_file)

        while state_name not in {"ACTIVE", "FAILED"}:
            if time.monotonic() >= deadline:
                raise TimeoutError("Gemini не успел обработать видео за отведённое время")

            await asyncio.sleep(2)
            uploaded_file = await asyncio.to_thread(
                gemini_client.files.get,
                name=uploaded_file.name,
            )
            state_name = _file_state_name(uploaded_file)

        if state_name == "FAILED":
            raise RuntimeError("Gemini не смог обработать загруженное видео")

        interaction = await gemini_client.aio.interactions.create(
            model=MODEL_NAME,
            input=[
                {
                    "type": "video",
                    "uri": uploaded_file.uri,
                    "mime_type": getattr(uploaded_file, "mime_type", None) or mime_type,
                },
                {"type": "text", "text": prompt},
            ],
            system_instruction=get_system_instruction(user_id),
            timeout=240,
        )

        answer = (getattr(interaction, "output_text", None) or "").strip()
        if not answer:
            answer = "Гав... Я посмотрел видео, но мысль убежала за хвостом. 🐶"
        return extract_sticker_marker(answer)

    finally:
        if uploaded_file is not None and getattr(uploaded_file, "name", None):
            try:
                await asyncio.to_thread(
                    gemini_client.files.delete,
                    name=uploaded_file.name,
                )
            except Exception:
                logging.exception("Не удалось удалить временный файл Gemini")

        if temp_path and os.path.exists(temp_path):
            try:
                os.remove(temp_path)
            except OSError:
                logging.exception("Не удалось удалить временный видеофайл")
