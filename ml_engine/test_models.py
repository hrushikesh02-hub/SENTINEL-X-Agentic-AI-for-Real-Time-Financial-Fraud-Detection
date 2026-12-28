import tempfile
import unittest
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from ml_engine.data import INPUTS
from ml_engine.models import Benchmark, CLASSIFIERS


class ModelTests(unittest.TestCase):
    def test_fit_freeze_and_reload(self):
        rng = np.random.default_rng(7)
        x = pd.DataFrame(rng.integers(1, 20, (1000, len(INPUTS))), columns=INPUTS)
        y = (x.amount_minor > 16).astype(int).to_numpy()
        model = Benchmark.fit(x.iloc[:700], y[:700])
        self.assertFalse(model.winner)
        val = x.iloc[700:]
        scores = model.select(val, y[700:])
        best = max(CLASSIFIERS, key=lambda name: scores[name]["average_precision"])
        self.assertEqual(model.winner, best)
        self.assertEqual(set(model.cutoffs), set(scores))
        with self.assertRaisesRegex(ValueError, "frozen"):
            model.select(val, y[700:])
        with self.assertRaisesRegex(ValueError, "order"):
            model.signals(val.iloc[:, ::-1])
        expected = model.signals(val)
        np.testing.assert_allclose(expected["isolation"], -model.detector.score_samples(val))
        self.assertTrue(np.isfinite(expected["combined"]).all())
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "model.joblib"
            joblib.dump(model, path)
            restored = joblib.load(path)
            for name, signal in restored.signals(val).items():
                np.testing.assert_allclose(signal, expected[name])

    def test_invalid_target(self):
        with self.assertRaises(ValueError):
            Benchmark.fit(pd.DataFrame(columns=INPUTS), np.zeros(10))
