import csv
import hashlib
import json
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from data_engineering.contract import COLUMNS, DataError, timestamp
from data_engineering.features import Cutoffs
from data_engineering.pipeline import Source, prepare

SOURCE = Source("fixture", "synthetic", "test-only")
CUTS = Cutoffs(*(timestamp(f"2026-01-0{i}T00:00:00Z") for i in (2, 3, 4)))
ROWS = [
    "1,t,c,x,y,,2026-01-03T00:00:00Z,2026-01-03T00:00:00Z,300,USD,,",
    "1,t,b,x,y,d,2026-01-02T00:00:00Z,2026-01-02T00:00:00Z,200,INR,1,2026-01-03T00:00:00Z",
    "1,t,a,x,y,d,2026-01-01T00:00:00Z,2026-01-01T00:00:00Z,100,INR,0,2026-01-01T00:00:00Z",
    "1,t,d,x,y,d,2026-01-04T00:00:00Z,2026-01-04T00:00:00Z,400,USD,,",
]


class PipelineTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name)
        self.path = self.base / "input.csv"
        self.out = self.base / "run"
        self.write_rows(ROWS + [ROWS[0]])

    def write_rows(self, rows):
        text = ",".join(COLUMNS) + "\n" + "\n".join(rows) + "\n"
        self.path.write_text(text, encoding="utf-8-sig")

    def run_batch(self):
        return prepare(self.path, self.out, SOURCE, CUTS)

    def test_manifest_and_exports(self):
        m = self.run_batch()
        self.assertEqual(json.loads((self.out / "manifest.json").read_text()), m)
        self.assertEqual(m["input_sha256"], hashlib.sha256(self.path.read_bytes()).hexdigest())
        self.assertEqual(m["input_rows"], 5)
        self.assertEqual(m["duplicates_removed"], 1)
        self.assertEqual(m["excluded_at_or_after_as_of"], 1)
        self.assertEqual(m["splits"]["test"]["missing_device"], 1)
        self.assertEqual(m["splits"]["train"]["label_counts"], {"0": 1, "1": 0})
        self.assertEqual(len(m["output_sha256"]), 6)
        for name, digest in m["output_sha256"].items():
            self.assertEqual(digest, hashlib.sha256((self.out / name).read_bytes()).hexdigest())
        for split, label in (("train", "0"), ("validation", ""), ("test", "")):
            with (self.out / f"{split}_features.csv").open() as stream:
                features = next(csv.DictReader(stream))
            with (self.out / f"{split}_labels.csv").open() as stream:
                target = next(csv.DictReader(stream))
            self.assertEqual(target["label"], label)
            self.assertEqual(features["event_id"], target["event_id"])
            self.assertEqual(list(features), [*m["join_keys"], "received_at", *m["feature_columns"]])
            self.assertFalse({"label", "label_available_at", "account_id"} & features.keys())

    def test_reproducible_and_order_independent(self):
        original = self.run_batch()
        self.assertEqual(prepare(self.path, self.base / "copy", SOURCE, CUTS), original)
        self.write_rows(reversed(ROWS))
        reordered = prepare(self.path, self.base / "reordered", SOURCE, CUTS)
        self.assertEqual(original["output_sha256"], reordered["output_sha256"])

    def test_no_partial_or_overwritten_output(self):
        self.write_rows(ROWS[:1])
        with self.assertRaisesRegex(DataError, "empty train"):
            self.run_batch()
        self.assertEqual(list(self.base.iterdir()), [self.path])
        self.out.mkdir()
        with self.assertRaisesRegex(DataError, "already exists"):
            self.run_batch()

    def test_cli_rejects_malformed_csv_safely(self):
        self.write_rows(["sensitive@example.com"])
        result = subprocess.run(
            [sys.executable, "-B", "-m", "data_engineering", "prepare",
             "--input", str(self.path), "--output", str(self.out),
             "--source-id", "sample", "--permission-ref", "local", "--retention-ref", "temp",
             "--validation-start", "2026-01-02T00:00:00Z", "--test-start", "2026-01-03T00:00:00Z",
             "--as-of", "2026-01-04T00:00:00Z"], capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("line 2", result.stderr)
        self.assertNotIn("sensitive", result.stderr)
        self.assertFalse(self.out.exists())

    def test_provenance_requires_policy_ids(self):
        with self.assertRaises(DataError):
            Source("fixture", "", "test-only")
