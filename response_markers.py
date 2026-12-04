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
