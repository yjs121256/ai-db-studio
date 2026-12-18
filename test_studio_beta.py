import csv
import unittest
from io import StringIO
from urllib.parse import parse_qs, urlsplit
from streamlit.testing.v1 import AppTest
from studio_beta import calculate, report, interest_url


class Monthly(unittest.TestCase):
    def test_approved_is_not_paid(self):
        rows, profit, after = calculate([(10, 10, 0, 0), (0, 0, 30000, 1000), (0, 0, 0, 0)])
        self.assertEqual((profit, after), (29000, 0))
        self.assertEqual(rows[1][3], "—")
        output = list(csv.reader(StringIO(report(rows).decode("utf-8-sig"))))
        self.assertEqual(len(output), 4)
        self.assertEqual(output[2][-1], "29000")

    def test_guardrails(self):
        for bad in [(1, 2, 0, 0), (1, 1, -50, 0), (1, 0, 5.5, 0)]:
            with self.assertRaises(ValueError):
                calculate([bad, (0, 0, 0, 0), (0, 0, 0, 0)])

    def test_optional_email(self):
        link = urlsplit(interest_url())
        self.assertEqual((link.scheme, link.path), ("mailto", "yjs121256@gmail.com"))
        self.assertEqual(set(parse_qs(link.query)), {"body", "subject"})

    def test_app(self):
        app = AppTest.from_file("app.py", default_timeout=15)
        app.query_params["beta"] = "1"
        app.run()
        self.assertFalse(app.exception)
        self.assertEqual(len(app.number_input), 12)
        app.number_input[1].set_value(1).run()
        self.assertTrue(app.error)
        app.number_input[0].set_value(4)
        app.number_input[2].set_value(51000)
        app.number_input[3].set_value(2000).run()
        self.assertFalse(app.error)
        self.assertEqual(app.metric[-1].value, "20,000원")
        self.assertNotIn("51000", str([item.value for item in app.markdown]))
        app.toggle[0].set_value(True).run()
        self.assertEqual(app.metric[-1].value, "28,700원")
        self.assertFalse(app.exception)
        app.toggle[0].set_value(False).run()
        self.assertEqual(app.metric[-1].value, "20,000원")

    def test_bridge_does_not_get_beta(self):
        app = AppTest.from_file("app.py", default_timeout=15)
        app.query_params.update({"beta": "1", "go":"x"})
        app.run()
        self.assertTrue(app.error)
        self.assertFalse(app.metric)
