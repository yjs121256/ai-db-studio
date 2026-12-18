import unittest
from urllib.parse import parse_qsl, urlsplit
from unittest.mock import patch

from streamlit.testing.v1 import AppTest


class Demo(unittest.TestCase):
    @patch.dict("os.environ", {"GEMINI_API_KEY": "", "PRICE_CSV_URL": "", "CPA_HOSTS": "example.org"})
    def test_flow(self):
        a = AppTest.from_file("app.py").run()
        self.assertFalse(a.exception)
        for i, cid in enumerate(["home", "dental", "car", "water", "law"]):
            a.button[i].click().run()
            self.assertEqual(a.session_state["cid"], cid)
            self.assertIn("브릿지", a.session_state["nav"])
        for url in ["javascript:alert(1)", "https://example.org@other.org", "https://example.org/?phone=01000000000"]:
            a.text_input[0].set_value(url).run()
            self.assertTrue(a.error)
        a.text_input[0].set_value("https://example.org/?ref=123").run()
        for i, channel in enumerate(["blog", "threads", "daangn"]):
            link = a.code[i].value
            q = dict(parse_qsl(urlsplit(link).query))
            self.assertEqual(q["utm_source"], channel)
            page = AppTest.from_file("app.py")
            page.query_params.update(q)
            page.run()
            self.assertFalse(page.exception)
            self.assertEqual(len(page.tabs), 0)
            self.assertIn("example.org", page.text[0].value)
            a.selectbox[0].set_value(channel).run()
            a.button[5].click().run()
            self.assertIn(link, a.code[-1].value)
            self.assertIn("[광고]", a.code[-1].value)
        a.toggle[0].set_value(True).run()
        self.assertTrue(a.session_state["plan"])
        a.toggle[0].set_value(False).run()
        self.assertIsNone(a.session_state["plan"])
        a.slider[0].set_value(0).run()
        self.assertEqual(a.metric[-1].value, "0.00배")
        self.assertFalse(a.exception)


if __name__ == "__main__":
    unittest.main()
