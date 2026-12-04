import os
import tempfile
import unittest
from types import SimpleNamespace

os.environ.setdefault("BOT_TOKEN", "test-token")
os.environ.setdefault("GEMINI_API_KEY", "test-gemini-key")
os.environ.setdefault("ADMIN_ID", "123456789")

import profile_store
from config import get_system_instruction


class ProfileStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        profile_store.DATABASE_PATH = os.path.join(self.temp_dir.name, "mops.sqlite3")
        profile_store.init_database()
        self.user = SimpleNamespace(
            id=7187923778,
            username="test_user",
            full_name="Тестовый пользователь",
        )

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_profile_and_nickname_are_persisted(self):
        profile_store.record_interaction(self.user, "Зови меня Лёша, я играю в Roblox")
        profile = profile_store.get_profile(self.user.id)
        self.assertEqual(profile["nickname"], "Лёша")
        self.assertIn("Roblox и игры", profile["topics_json"])
        self.assertGreaterEqual(profile["message_count"], 1)

    def test_direct_insult_causes_playful_offense_and_apology_clears_it(self):
        profile_store.record_interaction(self.user, "ты еблан")
        profile = profile_store.get_profile(self.user.id)
        self.assertEqual(profile["mood"], "offended")

        profile_store.record_interaction(self.user, "Прости, мопс, я не хотел")
        profile = profile_store.get_profile(self.user.id)
        self.assertEqual(profile["mood"], "happy")

    def test_insult_about_someone_else_does_not_offend_mops(self):
        profile_store.record_interaction(self.user, "Нет, он еблан")
        profile = profile_store.get_profile(self.user.id)
        self.assertNotEqual(profile["mood"], "offended")

    def test_history_is_limited_and_survives_database_reinitialization(self):
        for number in range(10):
            profile_store.append_conversation_turns(
                self.user.id,
                f"вопрос {number}",
                f"ответ {number}",
            )
        history = profile_store.load_conversation(self.user.id)
        self.assertEqual(len(history), profile_store.MAX_HISTORY_MESSAGES)
        self.assertEqual(history[-1]["text"], "ответ 9")

        profile_store.init_database()
        history_after_restart = profile_store.load_conversation(self.user.id)
        self.assertEqual(history_after_restart, history)

    def test_recent_jokes_and_profile_prompt(self):
        profile_store.ensure_profile(self.user.id, self.user.username, self.user.full_name)
        profile_store.record_joke(self.user.id, "шутка про миску")
        profile_store.record_interaction(self.user, "ахах, это смешно, давай про игры")
        profile_store.record_interaction(self.user, "ахах")
        profile_store.record_interaction(self.user, "лол")
        prompt = profile_store.get_profile_prompt(self.user.id)
        self.assertIn("Темы, которые пользователь часто обсуждал", prompt)
        self.assertIn("Пользователь часто смеётся", prompt)
        self.assertIn("шутка про миску", prompt)

    def test_brother_mops_instruction_is_limited_to_configured_user(self):
        brother_prompt = get_system_instruction(1044502892)
        regular_prompt = get_system_instruction(7187923778)
        self.assertIn("БРАТ-МОПС", brother_prompt)
        self.assertNotIn("БРАТ-МОПС", regular_prompt)

    def test_forget_removes_profile_and_history(self):
        profile_store.record_interaction(self.user, "Привет, мопс")
        profile_store.append_conversation_turns(self.user.id, "вопрос", "ответ")
        profile_store.forget_user(self.user.id)
        profile = profile_store.get_profile(self.user.id)
        self.assertEqual(profile["message_count"], 0)
        self.assertEqual(profile_store.load_conversation(self.user.id), [])


if __name__ == "__main__":
    unittest.main()
