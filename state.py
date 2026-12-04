"""In-memory state. It is reset whenever the Railway service restarts."""

conversations = {}
admin_reply_targets = {}
group_context = {}

# Sticker IDs are loaded lazily from their corresponding public Telegram sets.
stickers_by_type = {}
sticker_sets_loaded = set()
sticker_retry_after = {}
