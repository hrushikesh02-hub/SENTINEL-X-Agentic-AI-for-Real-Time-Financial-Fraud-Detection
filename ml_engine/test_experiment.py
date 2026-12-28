import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd

from ml_engine.data import INPUTS, Split
from ml_engine.experiment import freeze, holdout, restore, score, track
from ml_engine.test_data import example


class ExperimentTests(unittest.TestCase):
    def test_separation_and_artifacts(self):
        rng = np.random.default_rng(42)
        x = pd.DataFrame(rng.integers(0, 5, size=(600, len(INPUTS))), columns=INPUTS)
        data = Split(x, (x.amount_minor == 4).to_numpy(dtype=int), np.arange(600) % 8)
        manifest = {"input_sha256": "fixture", "output_sha256": {},
                    "feature_version": "1", "schema_version": "1"}
        with (tempfile.TemporaryDirectory() as tmp,
              patch("ml_engine.experiment.check_manifest", return_value=manifest),
              patch("ml_engine.experiment.load", return_value=data) as loader):
            folder = Path(tmp) / "model"
            info = freeze(folder)
            self.assertEqual([call.args[1] for call in loader.call_args_list],
                             ["train", "validation"])
            self.assertFalse((folder / "test.json").exists())
            with self.assertRaises(FileExistsError):
                freeze(folder)
            report = holdout(folder)
            self.assertEqual(loader.call_args.args[1], "test")
            self.assertEqual(report["rows"], len(x))
            self.assertEqual(info["winner"], restore(folder).winner)
            with self.assertRaises(FileExistsError):
                holdout(folder)
            example().to_csv(folder / "input.csv", index=False)
            score(folder, folder / "input.csv", folder / "scores.csv")
            scored = pd.read_csv(folder / "scores.csv")
            self.assertEqual(len(scored), 2)
            self.assertIn("anomaly_score", scored)
            self.assertIn("supervised_score", scored)
            with patch("ml_engine.experiment.ARTIFACTS", Path(tmp)):
                self.assertTrue(track(folder))
                with self.assertRaises(FileExistsError):
                    track(folder)
            (folder / "benchmark.joblib").write_bytes(b"damaged")
            with self.assertRaisesRegex(ValueError, "damaged"):
                restore(folder)
