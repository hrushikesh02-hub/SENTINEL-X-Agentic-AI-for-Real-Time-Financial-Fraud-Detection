import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from data_engineering.contract import DataError
from data_engineering.demo import demo, generate
from data_engineering.pipeline import digest


class DemoTests(unittest.TestCase):
    def test_repeatable_source_and_end_to_end_counts(self):
        with TemporaryDirectory() as temp:
            output = Path(temp) / "sample"
            manifest = demo(output)
            self.assertEqual(manifest["input_rows"], 9090)
            self.assertEqual(manifest["duplicates_removed"], 90)
            self.assertEqual(manifest["excluded_at_or_after_as_of"], 0)
            self.assertEqual([p["rows"] for p in manifest["splits"].values()], [5400, 1800, 1800])
            for profile in manifest["splits"].values():
                self.assertEqual(profile["known_labels"] + profile["unknown_labels"], profile["rows"])
                self.assertGreater(profile["unknown_labels"], 0)
                self.assertGreater(profile["known_labels"], 0)
            self.assertTrue((output / "prepared" / "manifest.json").is_file())
            copy = Path(temp) / "copy.csv"
            generate(copy, 42)
            self.assertEqual(digest(copy), manifest["input_sha256"])
            with self.assertRaises(DataError):
                demo(output)

    def test_reject_invalid_seed(self):
        with TemporaryDirectory() as temp:
            with self.assertRaisesRegex(DataError, "seed"):
                demo(Path(temp) / "bad", -1)
