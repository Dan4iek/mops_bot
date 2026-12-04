"""Telegram document detection, download limits and text extraction."""

import html
import json
import logging
import os
import re
from html.parser import HTMLParser

from config import MAX_TELEGRAM_FILE_BYTES, VIDEO_EXTENSION_TO_MIME

MAX_DOCUMENT_TEXT_CHARS = 60000

# Office/OpenDocument and PDF are passed to Gemini as native document inputs.
NATIVE_DOCUMENTS = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".doc": "application/msword",
    ".dotx": "application/vnd.openxmlformats-officedocument.wordprocessingml.template",
    ".odt": "application/vnd.oasis.opendocument.text",
    ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    ".ppt": "application/vnd.ms-powerpoint",
    ".odp": "application/vnd.oasis.opendocument.presentation",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".xls": "application/vnd.ms-excel",
    ".ods": "application/vnd.oasis.opendocument.spreadsheet",
}

# Plain-text / source formats are decoded locally and supplied as text.
TEXT_DOCUMENTS = {
    ".txt", ".md", ".markdown", ".csv", ".tsv", ".log",
    ".json", ".xml", ".html", ".htm", ".rtf", ".yaml", ".yml",
    ".py", ".pyw", ".js", ".ts", ".tsx", ".jsx", ".css", ".scss",
    ".sql", ".ini", ".cfg", ".toml", ".sh", ".bash", ".bat", ".cmd",
    ".c", ".h", ".cpp", ".hpp", ".cs", ".java", ".go", ".rs",
    ".php", ".rb", ".swift", ".kt", ".gradle", ".dockerfile",
}

MIME_TO_EXTENSION = {
    mime: ext for ext, mime in NATIVE_DOCUMENTS.items()
}
MIME_TO_EXTENSION.update({
    "text/plain": ".txt",
    "text/markdown": ".md",
    "text/x-markdown": ".md",
    "text/csv": ".csv",
    "text/tab-separated-values": ".tsv",
    "text/html": ".html",
    "text/xml": ".xml",
    "application/json": ".json",
    "text/rtf": ".rtf",
    "application/rtf": ".rtf",
})


def get_document_info(message):
    """Return metadata for a supported document attached as Telegram Document."""
    document = getattr(message, "document", None)
    if document is None:
        return None

    filename = (getattr(document, "file_name", None) or "document").strip()
    extension = os.path.splitext(filename)[1].lower()
    mime_type = (getattr(document, "mime_type", None) or "").split(";")[0].strip().lower()

    if not extension and mime_type in MIME_TO_EXTENSION:
        extension = MIME_TO_EXTENSION[mime_type]
        filename = filename + extension

    # Video files sent as Telegram documents are handled by the video pipeline.
    if extension in VIDEO_EXTENSION_TO_MIME or mime_type.startswith("video/"):
        return None

    if extension in NATIVE_DOCUMENTS:
        mime_type = NATIVE_DOCUMENTS[extension]
        mode = "native"
        supported = True
    elif extension in TEXT_DOCUMENTS:
        if not mime_type:
            mime_type = _text_mime_for_extension(extension)
        mode = "text"
        supported = True
    else:
        mode = None
        supported = False

    return {
        "file_id": document.file_id,
        "file_size": getattr(document, "file_size", None),
        "filename": filename,
        "extension": extension,
        "mime_type": mime_type or "application/octet-stream",
        "mode": mode,
        "supported": supported,
    }


def _text_mime_for_extension(extension):
    if extension in {".html", ".htm"}:
        return "text/html"
    if extension == ".xml":
        return "text/xml"
    if extension == ".csv":
        return "text/csv"
    if extension == ".rtf":
        return "text/rtf"
    if extension in {".md", ".markdown"}:
        return "text/markdown"
    return "text/plain"


async def download_document(context, document_info):
    """Download a Telegram document under Bot API's 20 MB limit."""
    declared_size = document_info.get("file_size")
    if declared_size is not None and declared_size > MAX_TELEGRAM_FILE_BYTES:
        raise ValueError(
            "Файл больше 19 МиБ. Telegram Bot API не позволяет боту скачать такой файл."
        )

    telegram_file = await context.bot.get_file(document_info["file_id"])
    data = bytes(await telegram_file.download_as_bytearray())

    if len(data) > MAX_TELEGRAM_FILE_BYTES:
        raise ValueError(
            "Файл больше 19 МиБ. Отправь, пожалуйста, документ поменьше."
        )
    return data


class _TextOnlyHTMLParser(HTMLParser):
    """Extract visible HTML text while ignoring script and style blocks."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.hidden_depth = 0

    def handle_starttag(self, tag, attrs):
        if tag.lower() in {"script", "style", "noscript"}:
            self.hidden_depth += 1
        elif tag.lower() in {"p", "div", "br", "li", "tr", "h1", "h2", "h3"}:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag.lower() in {"script", "style", "noscript"} and self.hidden_depth:
            self.hidden_depth -= 1
        elif tag.lower() in {"p", "div", "li", "tr", "h1", "h2", "h3"}:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self.hidden_depth and data.strip():
            self.parts.append(data.strip())


def _decode_text(data):
    for encoding in ("utf-8-sig", "utf-16", "cp1251", "cp1252"):
        try:
            decoded = data.decode(encoding)
        except (UnicodeDecodeError, LookupError):
            continue
        if decoded:
            replacement_ratio = decoded.count("\ufffd") / max(1, len(decoded))
            if replacement_ratio < 0.02:
                return decoded
    return data.decode("utf-8", errors="replace")


def _rtf_to_text(raw_text):
    try:
        from striprtf.striprtf import rtf_to_text
    except ImportError as exc:
        raise ValueError(
            "Для чтения RTF не установлена библиотека striprtf. "
            "Обнови requirements.txt и повтори Deploy."
        ) from exc
    return rtf_to_text(raw_text)


def extract_text_document(data, document_info):
    """Extract readable text from common text/code formats."""
    extension = document_info["extension"]
    text = _decode_text(data)

    if extension == ".rtf":
        text = _rtf_to_text(text)
    elif extension in {".html", ".htm"}:
        parser = _TextOnlyHTMLParser()
        parser.feed(text)
        text = " ".join(parser.parts)
        text = html.unescape(text)
    elif extension == ".json":
        try:
            text = json.dumps(json.loads(text), ensure_ascii=False, indent=2)
        except json.JSONDecodeError:
            pass

    text = re.sub(r"\r\n?", "\n", text).strip()
    if not text:
        raise ValueError("В этом документе не удалось найти читаемый текст.")

    if len(text) > MAX_DOCUMENT_TEXT_CHARS:
        text = (
            text[:MAX_DOCUMENT_TEXT_CHARS]
            + "\n\n[Документ обрезан: превышен лимит текста для одного запроса. "
              "Если важная информация находится в конце, попроси отправить нужный фрагмент отдельно.]"
        )

    return text


def supported_document_extensions():
    return sorted(set(NATIVE_DOCUMENTS) | TEXT_DOCUMENTS)
