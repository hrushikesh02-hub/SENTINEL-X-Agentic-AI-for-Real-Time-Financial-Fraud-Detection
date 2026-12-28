import csv
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from data_engineering.contract import DataError
from data_engineering.pipeline import digest
from data_engineering.sparkov import prepare_sparkov

HEADER = "trans_date_trans_time,trans_num,cc_num,merchant,amt,is_fraud,first\n"
ROWS = [
    "2018-12-31 23:59:59,e0,cardA,shop,2,0,ignored",
    "2019-01-01 00:00:00,e1,cardA,shop,12.34,0,ignored",
    "2019-02-24 00:00:00,e2,cardA,other,0.01,1,ignored",
    "2019-03-14 00:00:00,e3,cardB,shop,1.2,0,ignored",
    "2019-04-01 00:00:00,e4,cardB,shop,3,0,ignored",
]


class SparkovTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.archive = Path(temp.name) / "sample.zip"
        self.out = Path(temp.name) / "run"

    def build(self, rows):
        with ZipFile(self.archive, "w") as z:
            z.writestr("fraudTrain.csv", HEADER + "\n".join(rows))
            z.writestr("fraudTest.csv", "unused")
        return prepare_sparkov(self.archive, self.out)

    def test_dates_amounts_labels_and_aliases(self):
        result = self.build(ROWS)
        self.assertEqual([s["rows"] for s in result["splits"].values()], [1, 1, 1])
        with (self.out / "events.csv").open() as stream:
            rows = list(csv.DictReader(stream))
        self.assertEqual([r["amount_minor"] for r in rows], ["1234", "1", "120"])
        self.assertEqual([r["label"] for r in rows], ["0", "1", "0"])
        self.assertEqual(rows[0]["account_id"], rows[1]["account_id"])
        self.assertEqual(rows[0]["counterparty_id"], rows[2]["counterparty_id"])
        self.assertNotEqual(rows[0]["account_id"], rows[2]["account_id"])
        for value in ("ignored", "cardA", "shop"):
            self.assertNotIn(value, str(rows))
        details = json.loads((self.out / "source.json").read_text())
        self.assertEqual(details["archive_sha256"], digest(self.archive))
        self.assertEqual(details["events_sha256"], result["input_sha256"])
        with self.assertRaises(DataError):
            prepare_sparkov(self.archive, self.out)

    def test_does_not_round_fractional_cents(self):
        with self.assertRaisesRegex(DataError, "amount"):
            self.build([ROWS[1].replace("12.34", "12.345")])
        self.assertFalse(self.out.exists())
