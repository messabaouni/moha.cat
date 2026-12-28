import http.client
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlencode

from scripts import editor


class BookCoverTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.paths = patch.multiple(
            editor, CONTENT=root / "content", DRAFTS=root / "drafts", IMAGES=root / "images"
        )
        self.paths.start()
        self.server = editor.ThreadingHTTPServer((editor.HOST, 0), editor.Handler)
        self.port = patch.object(editor, "PORT", self.server.server_port)
        self.port.start()
        self.thread = threading.Thread(target=self.server.serve_forever)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.thread.join()
        self.server.server_close()
        self.port.stop()
        self.paths.stop()
        self.temp.cleanup()

    def request(self, method, path, body=None, headers=None):
        connection = http.client.HTTPConnection(editor.HOST, self.server.server_port)
        try:
            connection.request(method, path, body=body, headers=headers or {})
            response = connection.getresponse()
            return response.status, response.read().decode()
        finally:
            connection.close()

    def save(self, **fields):
        form = {
            "section": "lectures", "title": "Un llibre", "date": "2026-11-25",
            "description": "", "body": "Text", **fields,
        }
        return self.request(
            "POST", "/save", urlencode(form),
            {"Content-Type": "application/x-www-form-urlencoded"},
        )

    def test_save_book_fields(self):
        status, _ = self.save(author="L'autora", year="1999", status="llegint", draft="on")
        self.assertEqual(status, 200)
        meta, _ = editor.read_post(editor.DRAFTS / "lectures" / "un-llibre.md")
        self.assertEqual((meta["author"], meta["year"], meta["status"]), ("L'autora", "1999", "llegint"))
        status, page = self.request("GET", "/edit?section=lectures&slug=un-llibre")
        self.assertIn("L&#x27;autora", page)
        self.assertIn('value="1999"', page)

    def test_validation_retains_book_fields(self):
        status, page = self.save(date="incorrecta", author="Autora", year="1999")
        self.assertEqual(status, 400)
        self.assertIn('value="Autora"', page)
        self.assertIn('value="1999"', page)

    def test_non_books_do_not_save_book_fields(self):
        status, _ = self.save(section="escrits", author="Autora", year="1999")
        self.assertEqual(status, 200)
        contents = (editor.CONTENT / "escrits" / "un-llibre.md").read_text()
        self.assertNotIn("author:", contents)
        self.assertNotIn("year:", contents)

    def test_index_lists_newest_entries_first_in_each_section(self):
        for section in editor.SECTIONS:
            with self.subTest(section=section):
                for slug, date, draft in (
                    ("a-antiga", "2026-11-25", False),
                    ("b-sense-data", "", True),
                    ("c-recent", "2026-12-25", True),
                    ("d-recent", "2026-12-25", False),
                ):
                    meta = editor.default_meta(title=slug, date=date, draft=draft)
                    editor.save_post(section, slug, meta, "Text")

        status, page = self.request("GET", "/")
        self.assertEqual(status, 200)
        for section in editor.SECTIONS:
            with self.subTest(section=section):
                links = [
                    page.index(f"/edit?section={section}&slug={slug}")
                    for slug in ("c-recent", "d-recent", "a-antiga", "b-sense-data")
                ]
                self.assertEqual(links, sorted(links))

    def test_index_orders_notes_with_different_time_zones(self):
        for slug, date in (
            ("a-anterior", "2026-12-25T00:30+01:00"),
            ("b-posterior", "2026-12-24T23:45:00.123Z"),
        ):
            editor.save_post("miscellania", slug, editor.default_meta(date=date), "Nota")

        status, page = self.request("GET", "/")
        self.assertEqual(status, 200)
        self.assertLess(page.index("slug=b-posterior"), page.index("slug=a-anterior"))

    def test_unsupported_upload_is_rejected(self):
        multipart = (
            b'--boundary\r\nContent-Disposition: form-data; name="image"; '
            b'filename="cover.txt"\r\n\r\ninvalid\r\n--boundary--\r\n'
        )
        status, message = self.request(
            "POST", "/upload", multipart,
            {"Content-Type": "multipart/form-data; boundary=boundary"},
        )
        self.assertEqual(status, 400)
        self.assertIn("Format d'imatge no adm", message)


if __name__ == "__main__":
    unittest.main()
