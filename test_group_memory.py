import os
import unittest

os.environ.setdefault("BOT_TOKEN", "test-token")
os.environ.setdefault("GEMINI_API_KEY", "test-gemini-key")
os.environ.setdefault("ADMIN_ID", "123456789")

from group_memory import (
    fresh_context,
    append_group_turn,
    context_for_gemini,
    seed_after_mops_reply,
)
from state import group_context


class GroupMemoryTests(unittest.TestCase):
    def setUp(self):
        group_context.clear()
        self.now = 1000.0

    def tearDown(self):
        group_context.clear()

    def test_limit_is_ten_and_roles_are_kept(self):
        for number in range(12):
            append_group_turn(-100, "user", f"Участник: сообщение {number}", self.now + number)
        context = fresh_context(-100, self.now + 12)
        self.assertEqual(len(context), 10)
        self.assertIn("сообщение 11", context[-1]["text"])
        self.assertEqual(len(context_for_gemini(context)), 10)

    def test_mops_reply_is_kept_for_next_reply(self):
        previous = [
            {"time": self.now, "role": "user", "text": "Алекс: что случилось?"},
        ]
        seed_after_mops_reply(
            -100,
            previous,
            "Алекс",
            "мопс, объясни",
            "Гав! Сейчас объясню.",
            self.now + 1,
        )
        context = context_for_gemini(fresh_context(-100, self.now + 2))
        self.assertEqual(context[-1]["role"], "model")
        self.assertIn("Гав! Сейчас объясню", context[-1]["text"])

    def test_context_expires_after_ttl(self):
        append_group_turn(-100, "user", "старое сообщение", self.now)
        self.assertEqual(len(fresh_context(-100, self.now + 30)), 1)
        self.assertEqual(fresh_context(-100, self.now + 121), [])
        self.assertNotIn(-100, group_context)


if __name__ == "__main__":
    unittest.main()
