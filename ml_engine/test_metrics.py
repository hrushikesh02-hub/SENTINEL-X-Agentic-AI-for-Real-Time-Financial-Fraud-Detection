import unittest

import numpy as np
from sklearn.metrics import average_precision_score

from ml_engine.metrics import ap_interval, evaluate, validation_cutoff


class MetricsTests(unittest.TestCase):
    def test_boundary_tie(self):
        scores = np.array([0.9, 0.8, 0.8] + [0.1] * 197, dtype=np.float32)
        y = np.array([1, 1] + [0] * 198)
        m = evaluate(y, scores, validation_cutoff(scores), True)
        self.assertEqual(m["frozen"]["alerts"], 1)
        self.assertEqual(m["top_1pct"]["tp"], 2)
        self.assertIn("brier", m)

    def test_threshold_applied_without_retuning(self):
        cutoff = validation_cutoff(np.arange(100, dtype=float))
        y = np.array([1, 0] * 50)
        m = evaluate(y, np.arange(100, dtype=float) + 10, cutoff, False)
        self.assertEqual(m["frozen"]["alerts"], 11)
        self.assertEqual(m["top_1pct"]["alerts"], 1)
        self.assertNotIn("brier", m)

    def test_day_bootstrap_matches_sklearn_with_ties(self):
        scores = np.array([0.9, 0.9, 0.1, 0.3, 0.8, 0.1])
        y = np.array([1, 0, 0, 1, 1, 0])
        days = np.array([1, 1, 1, 2, 2, 2])
        rng = np.random.default_rng(42)
        expected = []
        for _ in range(30):
            idx = np.concatenate([np.where(days == d)[0] for d in rng.integers(1, 3, size=2)])
            expected.append(average_precision_score(y[idx], scores[idx]))
        np.testing.assert_allclose(ap_interval(y, scores, days, 30),
                                   np.quantile(expected, [0.025, 0.975]))

    def test_invalid_scores(self):
        with self.assertRaises(ValueError):
            validation_cutoff(np.full(300, np.nan))
