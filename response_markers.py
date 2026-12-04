"""Helpers for internal model markers, kept separate from API clients for easy testing."""


def extract_response_markers(text):
    """Remove internal sticker/joke markers before sending an answer to Telegram."""
    markers = {
        "[[MOPS_STICKER_DOG]]": "dog",
        "[[MOPS_STICKER_HEARTS]]": "hearts",
        "[[MOPS_STICKER_SAD]]": "sad",
    }
    selected_sticker = None

    for marker, category in markers.items():
        if marker in text:
            if selected_sticker is None:
                selected_sticker = category
            text = text.replace(marker, "")

    is_joke = "[[MOPS_JOKE]]" in text
    text = text.replace("[[MOPS_JOKE]]", "")
    return text.strip(), selected_sticker, is_joke


def parse_generated_answer(text, serious_mode=False):
    """Remove internal markers and suppress playful stickers in serious mode."""
    parsed = extract_response_markers(text or "")
    if serious_mode:
        return parsed[0], None, False
    return parsed


_DIRECT_INSULT_WORDS = (
    "туп", "дурак", "идиот", "дебил", "кретин", "лох", "урод",
    "мраз", "ничтож", "бесполез", "твар", "говно", "сволоч",
    "заткнись", "отвали", "ненавижу тебя", "ты бесишь", "ты достал",
    "пошёл нах", "пошел нах", "пошёл на х", "пошел на х",
)
_DIRECT_TARGET_WORDS = ("мопс", "ты", "тебя", "тебе", "твой", "твоя", "твоё", "твою", "бот")

def should_react_sad(user_text):
    """Detect a likely insult directed at Mops, not profanity about a third party."""
    import re

    text = (user_text or "").casefold().replace("ё", "е")
    if not text.strip():
        return False
    has_insult = any(word.replace("ё", "е") in text for word in _DIRECT_INSULT_WORDS)
    if not has_insult:
        return False
    has_target = any(re.search(rf"\b{re.escape(word.replace('ё', 'е'))}\b", text) for word in _DIRECT_TARGET_WORDS)
    # Direct second-person insults can omit an explicit name: e.g. «дебил».
    # Keep a narrow fallback for short messages to avoid reacting to third-party talk.
    return has_target or len(text.split()) <= 2
