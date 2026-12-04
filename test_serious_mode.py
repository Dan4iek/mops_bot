import unittest

from serious_mode import (
    extract_serious_trigger,
    set_pending_serious,
    has_pending_serious,
    consume_pending_serious,
    clear_pending_serious,
)
from response_markers import parse_generated_answer


class SeriousModeTests(unittest.TestCase):
    def tearDown(self):
        clear_pending_serious("private", 1001)
        clear_pending_serious("group", 1001, -10001)
        clear_pending_serious("group", 1002, -10001)

    def test_phrase_with_yo_is_detected_and_removed(self):
        text, triggered = extract_serious_trigger(
            "Мопс по серьёзному, объясни разницу между инфляцией и дефляцией"
        )
        self.assertTrue(triggered)
        self.assertEqual(text, "объясни разницу между инфляцией и дефляцией")

    def test_phrase_without_yo_is_detected(self):
        text, triggered = extract_serious_trigger(
            "мопс по серьезному: почему возникает гром?"
        )
        self.assertTrue(triggered)
        self.assertEqual(text, "почему возникает гром")

    def test_regular_text_does_not_trigger(self):
        text, triggered = extract_serious_trigger("Мопс, как дела?")
        self.assertFalse(triggered)
        self.assertEqual(text, "Мопс, как дела?")

    def test_standalone_phrase_arms_one_next_private_message(self):
        text, triggered = extract_serious_trigger("Мопс по серьёзному")
        self.assertTrue(triggered)
        self.assertEqual(text, "")
        set_pending_serious("private", 1001, now=100.0)
        self.assertTrue(has_pending_serious("private", 1001, now=101.0))
        self.assertTrue(consume_pending_serious("private", 1001, now=101.0))
        self.assertFalse(consume_pending_serious("private", 1001, now=102.0))

    def test_pending_group_mode_is_scoped_to_user_and_group(self):
        set_pending_serious("group", 1001, -10001, now=100.0)
        self.assertTrue(has_pending_serious("group", 1001, -10001, now=101.0))
        self.assertFalse(has_pending_serious("group", 1002, -10001, now=101.0))
        self.assertFalse(has_pending_serious("group", 1001, -10002, now=101.0))

    def test_pending_mode_expires(self):
        set_pending_serious("private", 1001, now=100.0)
        self.assertFalse(has_pending_serious("private", 1001, now=401.0))

    def test_serious_answer_suppresses_sticker_and_joke_markers(self):
        answer, sticker_type, is_joke = parse_generated_answer(
            "Содержательный ответ.\n[[MOPS_STICKER_SAD]]\n[[MOPS_JOKE]]",
            serious_mode=True,
        )
        self.assertEqual(answer, "Содержательный ответ.")
        self.assertIsNone(sticker_type)
        self.assertFalse(is_joke)

    def test_normal_answer_keeps_existing_markers(self):
        answer, sticker_type, is_joke = parse_generated_answer(
            "Забавный ответ.\n[[MOPS_STICKER_DOG]]\n[[MOPS_JOKE]]",
            serious_mode=False,
        )
        self.assertEqual(answer, "Забавный ответ.")
        self.assertEqual(sticker_type, "dog")
        self.assertTrue(is_joke)


if __name__ == "__main__":
    unittest.main()
