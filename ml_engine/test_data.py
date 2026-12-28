import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pandas as pd

from data_engineering.features import FEATURES
from ml_engine.data import INPUTS, KEYS, load, matrix, verified_csv


def example():
    return pd.DataFrame([
        ["sparkov", "a", "2019-01-01T00:00:01Z", 100, "USD", 0, 1, 0, 1,
         0, 0, 0, 0, 0, 0, 0],
        ["sparkov", "b", "2019-01-01T00:00:02Z", 200, "USD", 0, 1, 0, 1,
         1, 100, 1, 100, 1, 0, 0],
    ], columns=[*KEYS, "received_at", *FEATURES])


class InputTests(unittest.TestCase):
    def test_allowlist(self):
        frame = example()
        self.assertEqual(list(matrix(frame)), INPUTS)
        self.assertFalse(set(KEYS + ["label", "received_at", "currency"]) & set(INPUTS))
        with self.assertRaises(ValueError):
            matrix(frame.assign(label=1))

    def test_invalid_inputs(self):
        for name, value in [("event_id", "a"), ("amount_minor", -1), ("currency", "INR"),
                            ("device_missing", 0), ("event_hour_utc", 24), ("count_1h", None)]:
            with self.subTest(name=name), self.assertRaises(ValueError):
                matrix(example().assign(**{name: value}))

    def test_bad_digest(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "train_features.csv").write_bytes(b"altered")
            with self.assertRaisesRegex(ValueError, "checksum"):
                verified_csv(Path(tmp), "train_features.csv")

    def test_reject_wrong_order_and_split_crossing(self):
        frame = example()
        target = frame[KEYS].assign(label=[0, 1])
        with patch("ml_engine.data.verified_csv", side_effect=[frame, target.iloc[::-1]]):
            with self.assertRaisesRegex(ValueError, "misaligned"):
                load(Path("."), "train")
        frame.loc[1, "received_at"] = "2019-02-24T00:00:00Z"
        with patch.dict("ml_engine.data.WINDOWS", train=("2019-01-01", "2019-02-24", 2)):
            with patch("ml_engine.data.verified_csv", side_effect=[frame, target]):
                with self.assertRaisesRegex(ValueError, "window"):
                    load(Path("."), "train")
