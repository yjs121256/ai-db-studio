import csv
import json
import subprocess
import sys
import tempfile
import unittest
from io import StringIO
from pathlib import Path

from streamlit.testing.v1 import AppTest

from studio_settlement import CHANNELS, SHARED, FIELDS, SIZE_LIMIT, csv_bytes, settle, template

DAY = "2025-01-03"
ONE = (DAY, CHANNELS[0], 100000, "75,000", 5000, 3000)
TWO = (DAY, CHANNELS[1], 0, 25000, 0, 900)
FIXED = (DAY, SHARED, 0, 0, 0, 12000)


def ledger(*data):
    return csv_bytes([FIELDS, *data])


class Accounting(unittest.TestCase):
    def test_cash_only_and_costs_once(self):
        payload = ledger(ONE, TWO, FIXED)
        month = settle(payload)
        self.assertEqual(month.total.net, 79100)
        self.assertEqual(month.total.difference, 0)
        self.assertEqual(month.unmatched, list(CHANNELS[:2]))
        self.assertEqual(month.export(), settle(payload).export())
        rows = list(csv.reader(StringIO(month.export().decode("utf-8-sig"))))
        self.assertEqual(rows[-1], ["2025-01", "합계", "100000", "100000", "0", "5000", "15900", "79100"])

    def test_monthly_aggregation_and_loss(self):
        month = settle(ledger(
            (DAY, CHANNELS[0], 90000, 0, 0, 0),
            ("2025-01-04", CHANNELS[0], 0, 5000, 2000, 3000), FIXED))
        self.assertEqual(month.channels[CHANNELS[0]].difference, -85000)
        self.assertEqual(month.total.net, -12000)

    def test_zero_template_and_korean_excel(self):
        for data in (template(), template().decode("utf-8-sig").encode("cp949")):
            with self.subTest(header=data[:12]):
                self.assertEqual(settle(data).total.net, 0)
                self.assertEqual(settle(data).unmatched, [])

    def test_block_duplicates_or_missing_total(self):
        for payload in [ledger(ONE, ONE, FIXED), ledger(ONE), ledger(FIXED), ledger(),
                        ledger(ONE, FIXED, ("2025-01-04", *FIXED[1:])),
                        ledger(ONE, (DAY, SHARED, 1, 0, 0, 5000))]:
            with self.assertRaises(ValueError):
                settle(payload)

    def test_invalid_types_and_private_columns(self):
        personal = "개인정보테스트"
        payloads = [b"0" * (SIZE_LIMIT + 1), b"\xff\xff", b'"invalid',
                    csv_bytes([(*FIELDS, personal), (*ONE, personal)]),
                    ledger((DAY, personal, *ONE[2:]), FIXED),
                    ledger((*ONE, personal), FIXED)]
        for day in ("2025-02-01", "2025-01-35", "2100-07-01", "20250104"):
            payloads.append(ledger((day, *ONE[1:]), FIXED))
        for amount in ("", "1000.0", "-12", "1,2", "=5+5", "@SUM()", 10**12 + 1):
            payloads.append(ledger((*ONE[:-1], amount), FIXED))
        for payload in payloads:
            with self.subTest(payload=payload[:48]), self.assertRaises(ValueError) as err:
                settle(payload)
            self.assertNotIn(personal, str(err.exception))

    def test_command_exit_status_and_target(self):
        tool = str(Path(__file__).with_name("studio_settlement.py"))
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "month.csv"
            for payload, status in ((ledger(ONE, TWO, FIXED), 1), (template(), 0), (b"", 2)):
                source.write_bytes(payload)
                proc = subprocess.run([sys.executable, tool, str(source), "--target", "10000000"],
                                      capture_output=True)
                self.assertEqual(proc.returncode, status)
                if status != 2:
                    result = json.loads(proc.stdout)
                    self.assertEqual(result["shortfall"], 10000000 - result["net"])
                else:
                    self.assertFalse(proc.stdout)
                self.assertEqual(source.read_bytes(), payload)

    def test_view_isolation_and_bad_reload(self):
        app = AppTest.from_file("app.py", default_timeout=15)
        app.query_params["beta"] = "1"
        app.run()
        app.number_input[2].set_value(51000).run()
        app.radio[0].set_value("CSV 정산").run()
        self.assertFalse(app.metric)
        app.file_uploader[0].set_value(("month.csv", ledger(ONE, TWO, FIXED), "text/csv")).run()
        self.assertFalse(app.exception)
        self.assertEqual(app.metric[-1].value, "79,100원")
        self.assertTrue(app.warning)
        self.assertNotIn("79100", str([item.value for item in app.markdown]))
        app.file_uploader[0].set_value(("month.csv", ledger(ONE, ONE, FIXED), "text/csv")).run()
        self.assertTrue(app.error)
        self.assertFalse(app.metric)
        app.radio[0].set_value("직접 입력").run()
        self.assertFalse(app.exception)
        self.assertEqual(app.metric[0].value, "51,000원")


if __name__ == "__main__":
    unittest.main()
