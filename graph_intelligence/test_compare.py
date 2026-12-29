import unittest
from dataclasses import replace

import numpy as np

from graph_intelligence.compare import inputs, pair_interval, summary
from graph_intelligence.test_history import BASE


class ComparisonTests(unittest.TestCase):
    def test_embargo_and_duplicate_keys(self):
        cut = 1552521600  # 2019-03-14T00:00:00Z
        frame = inputs([BASE, replace(BASE, event_id="holdout", received_at=cut)])
        self.assertEqual(list(frame.index), [(BASE.tenant, BASE.event_id)])
        with self.assertRaises(ValueError):
            inputs([BASE, BASE])

    def test_identical_rankings(self):
        y = np.array([1, 0, 0, 1])
        scores = np.array([0.9, 0.3, 0.4, 0.6])
        self.assertEqual(pair_interval(y, scores, scores, np.array([1, 1, 2, 2]), 10), [0, 0])

    def test_capacity_and_ties(self):
        y = np.zeros(222, dtype=int)
        y[0] = 1
        result = summary(y, np.ones(222))
        self.assertEqual((result["alerts"], result["tp"]), (2, 1))
