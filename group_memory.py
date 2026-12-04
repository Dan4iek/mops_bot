"""Short-lived group context kept in RAM, not in the persistent user database."""

import time

from config import GROUP_CONTEXT_LIMIT, GROUP_CONTEXT_TTL_SECONDS
from state import group_context


def fresh_context(chat_id, now=None):
    """Return unexpired group turns and prune anything older than the TTL."""
    now = time.monotonic() if now is None else now
    saved = group_context.get(chat_id, [])
    fresh = [
        item for item in saved
        if now - item.get("time", 0) <= GROUP_CONTEXT_TTL_SECONDS
    ]
    if fresh:
        group_context[chat_id] = fresh[-GROUP_CONTEXT_LIMIT:]
    else:
        group_context.pop(chat_id, None)
    return group_context.get(chat_id, [])


def append_group_turn(chat_id, role, text, now=None):
    """Append a temporary turn; it is only sent to Gemini after an explicit call."""
    now = time.monotonic() if now is None else now
    turns = list(fresh_context(chat_id, now))
    turns.append({
        "time": now,
        "role": role if role in {"user", "model"} else "user",
        "text": (text or "")[:1200],
    })
    group_context[chat_id] = turns[-GROUP_CONTEXT_LIMIT:]
    return group_context[chat_id]


def context_for_gemini(turns):
    """Convert recent group turns to Gemini's user/model role history."""
    result = []
    for item in turns[-GROUP_CONTEXT_LIMIT:]:
        text = str(item.get("text", "")).strip()
        role = item.get("role", "user")
        if text and role in {"user", "model"}:
            result.append({"role": role, "text": text})
    return result


def seed_after_mops_reply(chat_id, previous_turns, user_name, user_text, mops_answer, now=None):
    """Keep the recent exchange available for a follow-up Reply to Mops."""
    now = time.monotonic() if now is None else now
    turns = list(previous_turns)
    turns.append({
        "time": now,
        "role": "user",
        "text": f"{user_name}: {(user_text or 'отправил(а) медиа')[:1000]}",
    })
    turns.append({
        "time": time.monotonic() if now is None else now,
        "role": "model",
        "text": f"Мопс: {(mops_answer or '')[:1200]}",
    })
    group_context[chat_id] = turns[-GROUP_CONTEXT_LIMIT:]
    return group_context[chat_id]


def clear_group_context(chat_id):
    group_context.pop(chat_id, None)
