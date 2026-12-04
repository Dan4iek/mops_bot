import os
import unittest
from types import SimpleNamespace

os.environ.setdefault("BOT_TOKEN", "test-token")
os.environ.setdefault("GEMINI_API_KEY", "test-gemini-key")
os.environ.setdefault("ADMIN_ID", "123456789")

from media import get_message_media


class MediaDetectionTests(unittest.TestCase):
    def test_telegram_mp4_animation_is_treated_as_video(self):
        animation = SimpleNamespace(
            file_id="animation-file-id",
            file_size=1024,
            mime_type="video/mp4",
            file_name="funny.gif",
        )
        message = SimpleNamespace(
            photo=None,
            video=None,
            video_note=None,
            animation=animation,
            sticker=None,
            document=None,
        )
        kind, info = get_message_media(message)
        self.assertEqual(kind, "video")
        self.assertEqual(info["file_id"], "animation-file-id")
        self.assertEqual(info["mime_type"], "video/mp4")

    def test_video_sticker_is_treated_as_video(self):
        sticker = SimpleNamespace(
            file_id="sticker-file-id",
            file_size=2048,
            is_video=True,
        )
        message = SimpleNamespace(
            photo=None,
            video=None,
            video_note=None,
            animation=None,
            sticker=sticker,
            document=None,
        )
        kind, info = get_message_media(message)
        self.assertEqual(kind, "video")
        self.assertEqual(info["mime_type"], "video/webm")


if __name__ == "__main__":
    unittest.main()
