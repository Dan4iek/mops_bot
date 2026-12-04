"""One-shot serious mode activated by the phrase 'мопс по серьёзному'."""

import re
import time


PENDING_SERIOUS_TTL_SECONDS = 5 * 60
_TRIGGER_PATTERN = re.compile(
    r"\bмопс\b[\s,!:;—-]*по\s+серьезному\b",
    re.IGNORECASE,
)
_PENDING = {}


def extract_serious_trigger(text):
    """Return (cleaned_text, triggered). Supports both е and ё spellings."""
    original = text or ""
    normalized = original.replace("Ё", "Е").replace("ё", "е")
    match = _TRIGGER_PATTERN.search(normalized)
    if not match:
        return original.strip(), False

    start, end = match.span()
    cleaned = original[:start] + original[end:]
    cleaned = re.sub(r"\s+", " ", cleaned)
    cleaned = re.sub(r"^[\s,.:;!?—-]+|[\s,.:;!?—-]+$", "", cleaned)
    return cleaned.strip(), True


def _key(scope, user_id, chat_id=None):
    if scope == "group":
        if chat_id is None:
            raise ValueError("Для группового серьёзного режима нужен chat_id")
        return ("group", int(chat_id), int(user_id))
    if scope == "private":
        return ("private", int(user_id))
    raise ValueError("scope должен быть private или group")


def set_pending_serious(scope, user_id, chat_id=None, now=None):
    """Activate serious mode for the next message from this user for five minutes."""
    now = time.monotonic() if now is None else now
    _PENDING[_key(scope, user_id, chat_id)] = now + PENDING_SERIOUS_TTL_SECONDS


def has_pending_serious(scope, user_id, chat_id=None, now=None):
    now = time.monotonic() if now is None else now
    key = _key(scope, user_id, chat_id)
    expires_at = _PENDING.get(key)
    if expires_at is None:
        return False
    if expires_at <= now:
        _PENDING.pop(key, None)
        return False
    return True


def consume_pending_serious(scope, user_id, chat_id=None, now=None):
    """Consume pending serious mode exactly once; expired flags are discarded."""
    now = time.monotonic() if now is None else now
    key = _key(scope, user_id, chat_id)
    expires_at = _PENDING.pop(key, None)
    return expires_at is not None and expires_at > now


def clear_pending_serious(scope, user_id, chat_id=None):
    _PENDING.pop(_key(scope, user_id, chat_id), None)
