"""Persistent per-user profiles and short conversation history backed by SQLite."""

import json
import logging
import os
import random
import re
import sqlite3
from contextlib import contextmanager
import time
from pathlib import Path

from config import MOPS_BROTHER_IDS

DATABASE_PATH = os.getenv("DATABASE_PATH", "/app/data/mops.sqlite3")
MAX_HISTORY_MESSAGES = 12
MAX_RECENT_TOPICS = 12
MAX_RECENT_JOKES = 8

MOODS = {
    "happy": "весёлый и дружелюбный",
    "sleepy": "сонный и немного ленивый, но добрый",
    "hungry": "голодный и периодически думает о корме",
    "hyperactive": "гиперактивный, энергичный и слегка суетливый",
    "offended": "комично обиженный и слегка надутый",
}

MOOD_DURATIONS = (45 * 60, 120 * 60)

TEASING_PATTERNS = [
    # Direct insults addressed to the bot; insults about a third person do not count.
    r"\bты\s+(?:туп(?:ой|ая|ица)?|дурак|дура|идиот(?:ка)?|лох|еблан|долбо[её]б|говно|мудак|скотина|чмо)\b",
    r"\bмопс(?:ик)?\s*[,!:]?\s*(?:ты\s+)?(?:туп(?:ой|ая|ица)?|дурак|дура|идиот(?:ка)?|лох|еблан|говно|бесполезный|мудак|чмо)\b",
    r"\bтупый\s+мопс\b",
    r"\bплохой\s+мопс\b",
    r"\bбесполезный\s+мопс\b",
    r"\bзаткнись\b",
    r"\bотвали[,!]?\s*(?:от\s+меня[,!]?\s*)?(?:мопс)?\b",
    r"\bиди\s+нахуй\b",
    r"\bпош[её]л\s+нахуй\b",
]
APOLOGY_PATTERN = re.compile(
    r"\b(извини|прости|сорри|не\s+обижайся|я\s+не\s+хотел)\b",
    re.IGNORECASE,
)
LAUGH_PATTERN = re.compile(
    r"(ахах|хах|хех|лол|ржу|😂|🤣|😆|😹|смешно)",
    re.IGNORECASE,
)
NOT_LAUGHING_PATTERN = re.compile(
    r"\bне\s+(?:смешно|смеюсь|смешит)\b",
    re.IGNORECASE,
)
PRAISE_PATTERN = re.compile(
    r"(спасибо|обожаю|люблю тебя|ты лучший|ты милашка|молодец|красавчик)",
    re.IGNORECASE,
)
NICKNAME_PATTERN = re.compile(
    r"(?:меня\s+зовут|зови\s+меня|называй\s+меня|можешь\s+называть\s+меня)\s+([\w-]{2,30})",
    re.IGNORECASE,
)

TOPIC_RULES = {
    "Roblox и игры": ("роблокс", "roblox", "майнкрафт", "minecraft", "игр", "гейм"),
    "Программирование и технологии": ("код", "python", "питон", "программ", "бот", "api", "компьютер", "нейросет", "ии"),
    "Учёба": ("учёб", "урок", "лаборатор", "экзамен", "домашн", "школ", "университет"),
    "Работа и проекты": ("работ", "проект", "задач", "команд", "разработчик"),
    "Друзья и общение": ("друг", "друз", "общени", "групп", "знаком"),
    "Отношения": ("отношен", "люблю", "нравится", "встреч", "девушк", "парень"),
    "Музыка и кино": ("музык", "песн", "фильм", "сериал", "кино", "аниме"),
    "Животные": ("собак", "кошк", "животн", "мопс", "котён", "щен"),
    "Путешествия": ("путешеств", "поездк", "отпуск", "стран", "город"),
    "Спорт": ("спорт", "футбол", "баскетбол", "трениров", "зал"),
}


def _connect():
    path = Path(DATABASE_PATH).expanduser()
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(str(path), timeout=15)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA busy_timeout = 15000")
    return connection


@contextmanager
def _db_connection():
    connection = _connect()
    try:
        with connection:
            yield connection
    finally:
        connection.close()


def init_database():
    """Create database tables. Safe to run on every process start."""
    with _db_connection() as connection:
        connection.execute("PRAGMA journal_mode = WAL")
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS profiles (
                user_id INTEGER PRIMARY KEY,
                username TEXT NOT NULL DEFAULT '',
                full_name TEXT NOT NULL DEFAULT '',
                nickname TEXT NOT NULL DEFAULT '',
                friendship_points INTEGER NOT NULL DEFAULT 0,
                message_count INTEGER NOT NULL DEFAULT 0,
                mood TEXT NOT NULL DEFAULT 'happy',
                mood_until REAL NOT NULL DEFAULT 0,
                offended_count INTEGER NOT NULL DEFAULT 0,
                joke_laughs INTEGER NOT NULL DEFAULT 0,
                topics_json TEXT NOT NULL DEFAULT '[]',
                jokes_json TEXT NOT NULL DEFAULT '[]',
                created_at REAL NOT NULL,
                updated_at REAL NOT NULL
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS conversation_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                created_at REAL NOT NULL
            )
            """
        )
        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_history_user_id_id "
            "ON conversation_history(user_id, id)"
        )
    logging.info("SQLite memory ready: %s", Path(DATABASE_PATH).expanduser().resolve())


def _json_list(value):
    try:
        result = json.loads(value or "[]")
        return result if isinstance(result, list) else []
    except (TypeError, json.JSONDecodeError):
        return []


def _friendship_level(points):
    if points >= 80:
        return "лучший друг"
    if points >= 50:
        return "близкий друг"
    if points >= 25:
        return "хороший друг"
    if points >= 10:
        return "приятель"
    if points >= 3:
        return "знакомый"
    return "новый знакомый"


def _random_mood(exclude=None):
    options = ["happy", "sleepy", "hungry", "hyperactive"]
    if exclude in options and len(options) > 1:
        options.remove(exclude)
    return random.choice(options)


def _ensure_profile(connection, user_id, username="", full_name=""):
    now = time.time()
    connection.execute(
        """
        INSERT INTO profiles (
            user_id, username, full_name, mood, mood_until, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(user_id) DO UPDATE SET
            username = CASE WHEN excluded.username != '' THEN excluded.username ELSE profiles.username END,
            full_name = CASE WHEN excluded.full_name != '' THEN excluded.full_name ELSE profiles.full_name END,
            updated_at = excluded.updated_at
        """,
        (
            int(user_id), username or "", full_name or "",
            _random_mood(), now + random.randint(*MOOD_DURATIONS), now, now,
        ),
    )
    return connection.execute(
        "SELECT * FROM profiles WHERE user_id = ?",
        (int(user_id),),
    ).fetchone()


def ensure_profile(user_id, username="", full_name=""):
    with _db_connection() as connection:
        row = _ensure_profile(connection, user_id, username, full_name)
        return dict(row)


def _extract_topics(text):
    lowered = (text or "").casefold()
    found = [label for label, words in TOPIC_RULES.items() if any(word in lowered for word in words)]
    return found


def _extract_nickname(text):
    match = NICKNAME_PATTERN.search(text or "")
    if not match:
        return None
    nickname = match.group(1).strip(".,!?;:")
    if nickname.casefold() in {"меня", "ты", "мопс", "бот"}:
        return None
    return nickname[:30]


def _detect_teasing(text):
    lowered = (text or "").casefold()
    return any(re.search(pattern, lowered, re.IGNORECASE) for pattern in TEASING_PATTERNS)


def record_interaction(user, text):
    """Update persistent profile after a direct interaction with the bot."""
    now = time.time()
    text = (text or "").strip()
    with _db_connection() as connection:
        row = _ensure_profile(
            connection,
            user.id,
            getattr(user, "username", None) or "",
            getattr(user, "full_name", None) or "",
        )

        mood = row["mood"]
        mood_until = row["mood_until"]
        offended_count = row["offended_count"]
        friendship_points = row["friendship_points"]
        message_count = row["message_count"]
        joke_laughs = row["joke_laughs"]
        nickname = row["nickname"]
        topics = _json_list(row["topics_json"])

        # An apology ends the playful offended state.
        if APOLOGY_PATTERN.search(text) and mood == "offended":
            mood = "happy"
            mood_until = now + 30 * 60
        elif _detect_teasing(text):
            mood = "offended"
            mood_until = now + 30 * 60
            offended_count += 1
        elif PRAISE_PATTERN.search(text) and mood != "offended":
            mood = "happy"
            mood_until = now + 20 * 60
        elif mood_until <= now:
            if mood == "offended":
                mood = "happy"
                mood_until = now + 30 * 60
            else:
                mood = _random_mood(exclude=mood)
                mood_until = now + random.randint(*MOOD_DURATIONS)

        new_nickname = _extract_nickname(text)
        if new_nickname:
            nickname = new_nickname

        text_lower = text.casefold()
        friendship_points = min(100, friendship_points + 1)
        if PRAISE_PATTERN.search(text):
            friendship_points = min(100, friendship_points + 1)
        if LAUGH_PATTERN.search(text) and not NOT_LAUGHING_PATTERN.search(text):
            joke_laughs += 1
            friendship_points = min(100, friendship_points + 1)

        topics_found = _extract_topics(text)
        for topic in topics_found:
            if topic in topics:
                topics.remove(topic)
            topics.append(topic)
        topics = topics[-MAX_RECENT_TOPICS:]

        connection.execute(
            """
            UPDATE profiles SET
                nickname = ?, friendship_points = ?, message_count = ?,
                mood = ?, mood_until = ?, offended_count = ?, joke_laughs = ?,
                topics_json = ?, updated_at = ?
            WHERE user_id = ?
            """,
            (
                nickname, friendship_points, message_count + 1,
                mood, mood_until, offended_count, joke_laughs,
                json.dumps(topics, ensure_ascii=False), now, int(user.id),
            ),
        )
        updated = connection.execute(
            "SELECT * FROM profiles WHERE user_id = ?",
            (int(user.id),),
        ).fetchone()
        return dict(updated)


def get_profile(user_id):
    with _db_connection() as connection:
        row = _ensure_profile(connection, user_id)
        now = time.time()
        if row["mood_until"] <= now:
            next_mood = "happy" if row["mood"] == "offended" else _random_mood(row["mood"])
            duration = 30 * 60 if next_mood == "happy" else random.randint(*MOOD_DURATIONS)
            connection.execute(
                "UPDATE profiles SET mood = ?, mood_until = ?, updated_at = ? WHERE user_id = ?",
                (next_mood, now + duration, now, int(user_id)),
            )
            row = connection.execute(
                "SELECT * FROM profiles WHERE user_id = ?",
                (int(user_id),),
            ).fetchone()
        return dict(row)


def get_profile_prompt(user_id):
    """Build compact personal context for Gemini without sending full profile data."""
    profile = get_profile(user_id)
    points = profile["friendship_points"]
    mood = profile["mood"]
    topics = _json_list(profile["topics_json"])
    jokes = _json_list(profile["jokes_json"])
    is_brother = int(user_id) in MOPS_BROTHER_IDS

    lines = [
        "ПАМЯТЬ О СОБЕСЕДНИКЕ (используй естественно, не перечисляй без повода):",
        "Это личный контекст только этого собеседника. Не переноси его на других людей.",
        "Не выдумывай сведения о пользователе; темы ниже означают только то, что их обсуждали.",
        "Учитывай близость отношений и настроение, но не упоминай очки дружбы без просьбы.",
        f"Имя в Telegram: {profile['full_name'] or 'неизвестно'}.",
        f"Прозвище пользователя: {profile['nickname'] or 'пока не указано'}.",
        f"Отношения: {_friendship_level(points)} ({points}/100).",
        f"Количество сообщений пользователя: {profile['message_count']}.",
        f"Твоё настроение рядом с этим человеком: {MOODS.get(mood, MOODS['happy'])}.",
    ]
    if mood == "offended":
        lines.append(
            "Ты сейчас комично обижен на этого пользователя. Немного дуйся и подшучивай, "
            "но не груби по-настоящему. Искреннее извинение можно принять."
        )
    if profile["joke_laughs"] >= 3:
        lines.append("Пользователь часто смеётся над шутками и любит юмор; можно чаще шутить, но не повторяться.")
    if topics:
        lines.append("Темы, которые пользователь часто обсуждал: " + ", ".join(topics) + ".")
    if jokes:
        lines.append(
            "Недавно использованные шутки (не повторяй дословно и придумывай новые): "
            + " | ".join(jokes[-MAX_RECENT_JOKES:])
        )
    if is_brother:
        lines.append("Это единственный брат-мопс из особого списка. Обращайся к нему именно «мопс».")
    return "\n".join(lines)


def append_conversation_turns(user_id, user_text, assistant_text):
    now = time.time()
    with _db_connection() as connection:
        connection.executemany(
            "INSERT INTO conversation_history (user_id, role, content, created_at) VALUES (?, ?, ?, ?)",
            [
                (int(user_id), "user", (user_text or "")[:8000], now),
                (int(user_id), "model", (assistant_text or "")[:8000], now + 0.001),
            ],
        )
        connection.execute(
            """
            DELETE FROM conversation_history
            WHERE user_id = ? AND id NOT IN (
                SELECT id FROM conversation_history
                WHERE user_id = ? ORDER BY id DESC LIMIT ?
            )
            """,
            (int(user_id), int(user_id), MAX_HISTORY_MESSAGES),
        )


def append_assistant_message(user_id, text):
    with _db_connection() as connection:
        connection.execute(
            "INSERT INTO conversation_history (user_id, role, content, created_at) VALUES (?, 'model', ?, ?)",
            (int(user_id), (text or "")[:8000], time.time()),
        )
        connection.execute(
            """
            DELETE FROM conversation_history
            WHERE user_id = ? AND id NOT IN (
                SELECT id FROM conversation_history
                WHERE user_id = ? ORDER BY id DESC LIMIT ?
            )
            """,
            (int(user_id), int(user_id), MAX_HISTORY_MESSAGES),
        )


def load_conversation(user_id):
    with _db_connection() as connection:
        rows = connection.execute(
            "SELECT role, content FROM conversation_history WHERE user_id = ? ORDER BY id DESC LIMIT ?",
            (int(user_id), MAX_HISTORY_MESSAGES),
        ).fetchall()
    return [
        {"role": row["role"], "text": row["content"]}
        for row in reversed(rows)
    ]


def clear_conversation(user_id):
    with _db_connection() as connection:
        connection.execute(
            "DELETE FROM conversation_history WHERE user_id = ?",
            (int(user_id),),
        )


def record_joke(user_id, joke_text):
    joke_text = re.sub(r"\s+", " ", (joke_text or "")).strip()
    if not joke_text:
        return
    with _db_connection() as connection:
        row = _ensure_profile(connection, user_id)
        jokes = _json_list(row["jokes_json"])
        if joke_text in jokes:
            jokes.remove(joke_text)
        jokes.append(joke_text[:180])
        jokes = jokes[-MAX_RECENT_JOKES:]
        connection.execute(
            "UPDATE profiles SET jokes_json = ?, updated_at = ? WHERE user_id = ?",
            (json.dumps(jokes, ensure_ascii=False), time.time(), int(user_id)),
        )


def set_nickname(user_id, nickname):
    nickname = (nickname or "").strip()[:30]
    if not nickname:
        return False
    with _db_connection() as connection:
        _ensure_profile(connection, user_id)
        connection.execute(
            "UPDATE profiles SET nickname = ?, updated_at = ? WHERE user_id = ?",
            (nickname, time.time(), int(user_id)),
        )
    return True


def forget_user(user_id):
    with _db_connection() as connection:
        connection.execute("DELETE FROM conversation_history WHERE user_id = ?", (int(user_id),))
        connection.execute("DELETE FROM profiles WHERE user_id = ?", (int(user_id),))


def format_profile_report(user_id):
    profile = get_profile(user_id)
    topics = _json_list(profile["topics_json"])
    jokes = _json_list(profile["jokes_json"])
    points = profile["friendship_points"]
    mood = MOODS.get(profile["mood"], MOODS["happy"])
    brother = "да" if int(user_id) in MOPS_BROTHER_IDS else "нет"
    username = f"@{profile['username']}" if profile["username"] else "отсутствует"
    return (
        "Профиль Мопса 🐶\n\n"
        f"ID: {user_id}\n"
        f"Имя: {profile['full_name'] or 'неизвестно'}\n"
        f"Username: {username}\n"
        f"Прозвище: {profile['nickname'] or 'не задано'}\n"
        f"Дружба: {_friendship_level(points)} ({points}/100)\n"
        f"Сообщений: {profile['message_count']}\n"
        f"Настроение: {mood}\n"
        f"Смеялся над шутками: {profile['joke_laughs']} раз\n"
        f"Количество случаев, когда Мопс обижался: {profile['offended_count']}\n"
        f"Мопс-брат: {brother}\n"
        f"Темы: {', '.join(topics) if topics else 'пока не определены'}\n"
        f"Последние шутки: {' | '.join(jokes) if jokes else 'пока нет'}"
    )


def friendship_level(points):
    return _friendship_level(points)
