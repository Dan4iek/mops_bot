"""In-memory state. It is reset whenever the Railway service restarts."""

conversations = {}
admin_reply_targets = {}
group_context = {}

stickers_by_type = None
sticker_retry_after = 0.0
