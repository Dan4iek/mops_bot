import asyncio
import os
import unittest
from types import SimpleNamespace

os.environ.setdefault("BOT_TOKEN", "test-token")
os.environ.setdefault("GEMINI_API_KEY", "test-gemini-key")
os.environ.setdefault("ADMIN_ID", "123456789")

import state
from config import STICKER_SET_NAMES, STICKER_EMOJI_MAP
from response_markers import extract_response_markers
from sticker_service import get_stickers_by_type


class FakeBot:
    def __init__(self):
        self.calls = []

    async def get_sticker_set(self, name):
        self.calls.append(name)
        if name == "Uzhas9314":
            stickers = [
                SimpleNamespace(file_id="dog-1", emoji="🐶"),
                SimpleNamespace(file_id="hearts-1", emoji="😍"),
                SimpleNamespace(file_id="other-1", emoji="🙂"),
            ]
        elif name == "myttcore":
            stickers = [
                SimpleNamespace(file_id="sad-1", emoji="😔"),
                SimpleNamespace(file_id="sad-2", emoji="😔"),
                SimpleNamespace(file_id="other-2", emoji="😢"),
            ]
        else:
            raise AssertionError(f"Unexpected sticker set: {name}")
        return SimpleNamespace(stickers=stickers)


class SadStickerTests(unittest.TestCase):
    def setUp(self):
        state.stickers_by_type = {}
        state.sticker_sets_loaded = set()
        state.sticker_retry_after = {}

    def test_sad_sticker_comes_from_my_sticker_set_and_emoji(self):
        bot = FakeBot()
        result = asyncio.run(get_stickers_by_type(bot))

        self.assertEqual(result["sad"], ["sad-1", "sad-2"])
        self.assertEqual(result["dog"], ["dog-1"])
        self.assertEqual(result["hearts"], ["hearts-1"])
        self.assertEqual(bot.calls.count("Uzhas9314"), 1)
        self.assertEqual(bot.calls.count("myttcore"), 1)
        self.assertEqual(STICKER_SET_NAMES["sad"], "myttcore")
        self.assertEqual(STICKER_EMOJI_MAP["sad"], {"😔"})

    def test_sad_marker_is_removed_from_public_answer(self):
        text, sticker_type, is_joke = extract_response_markers(
            "Ой, мопсу грустно. 🐶\n[[MOPS_STICKER_SAD]]"
        )
        self.assertEqual(text, "Ой, мопсу грустно. 🐶")
        self.assertEqual(sticker_type, "sad")
        self.assertFalse(is_joke)

    def test_no_sad_marker_for_normal_message(self):
        text, sticker_type, is_joke = extract_response_markers(
            "Привет, мопс! Как дела?"
        )
        self.assertEqual(text, "Привет, мопс! Как дела?")
        self.assertIsNone(sticker_type)
        self.assertFalse(is_joke)


if __name__ == "__main__":
    unittest.main()
