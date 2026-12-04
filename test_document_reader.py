import os
import unittest
from types import SimpleNamespace

os.environ.setdefault("BOT_TOKEN", "test-token")
os.environ.setdefault("GEMINI_API_KEY", "test-gemini-key")
os.environ.setdefault("ADMIN_ID", "123456789")

from document_reader import (
    get_document_info,
    extract_text_document,
    NATIVE_DOCUMENTS,
)


class DocumentReaderTests(unittest.TestCase):
    def make_message(self, filename, mime_type="application/octet-stream", size=1024):
        document = SimpleNamespace(
            file_id="test-file-id",
            file_name=filename,
            mime_type=mime_type,
            file_size=size,
        )
        return SimpleNamespace(document=document)

    def test_pdf_is_native_document(self):
        info = get_document_info(self.make_message("report.pdf", "application/pdf"))
        self.assertTrue(info["supported"])
        self.assertEqual(info["mode"], "native")
        self.assertEqual(info["mime_type"], "application/pdf")

    def test_office_files_are_native_documents(self):
        for extension in (".docx", ".xlsx", ".pptx", ".odt", ".ods", ".odp"):
            with self.subTest(extension=extension):
                info = get_document_info(self.make_message("file" + extension))
                self.assertTrue(info["supported"])
                self.assertEqual(info["mode"], "native")

    def test_text_formats_are_extracted_locally(self):
        info = get_document_info(self.make_message("notes.txt", "text/plain"))
        text = extract_text_document("Привет, Мопс!".encode("utf-8"), info)
        self.assertIn("Привет, Мопс!", text)

    def test_windows_russian_text_encoding(self):
        info = get_document_info(self.make_message("notes.txt", "text/plain"))
        text = extract_text_document("Привет, Мопс!".encode("cp1251"), info)
        self.assertIn("Привет, Мопс!", text)

    def test_json_is_pretty_printed(self):
        info = get_document_info(self.make_message("data.json", "application/json"))
        text = extract_text_document(b'{"name":"Mops","count":2}', info)
        self.assertIn('"name": "Mops"', text)

    def test_html_scripts_are_not_extracted(self):
        info = get_document_info(self.make_message("page.html", "text/html"))
        text = extract_text_document(
            b"<html><body><h1>Hello</h1><script>secret()</script></body></html>",
            info,
        )
        self.assertIn("Hello", text)
        self.assertNotIn("secret", text)

    def test_unknown_extension_is_rejected(self):
        info = get_document_info(self.make_message("program.exe", "application/octet-stream"))
        self.assertFalse(info["supported"])
        self.assertIsNone(info["mode"])

    def test_office_mime_map_has_expected_types(self):
        self.assertEqual(
            NATIVE_DOCUMENTS[".xlsx"],
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )


if __name__ == "__main__":
    unittest.main()
