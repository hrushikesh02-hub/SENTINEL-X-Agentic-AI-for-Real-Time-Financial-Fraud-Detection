import unittest

import numpy as np
import pandas as pd
from scipy.special import expit
from xgboost import XGBClassifier

from ml_engine.attribution import attribute, display_value, importance, reasons, validate
from ml_engine.data import INPUTS


def fixture():
    x = pd.DataFrame(0, index=range(128), columns=INPUTS)
    x["amount_minor"] = np.arange(1, 129)
    y = (x["amount_minor"] > 64).astype(int)
    model = XGBClassifier(n_estimators=8, max_depth=2, n_jobs=1, random_state=42)
    model.fit(x, y)
    return model, x


class AttributionTests(unittest.TestCase):
    def test_only_informative_feature_and_direction(self):
        model, x = fixture()
        a = attribute(model, x)
        self.assertLess(a.contributions[0, 0], 0)
        self.assertGreater(a.contributions[-1, 0], 0)
        np.testing.assert_array_equal(a.contributions[:, 1:], 0)
        np.testing.assert_allclose(expit(a.baseline + a.contributions.sum(axis=1)),
                                   model.predict_proba(x)[:, 1], atol=1e-6)
        self.assertEqual(importance(a.contributions)[0]["feature"], "amount_minor")
        self.assertEqual(importance(a.contributions[:0]), [])

    def test_independent_of_companion_rows(self):
        model, x = fixture()
        one = attribute(model, x.iloc[[93]])
        full = attribute(model, x)
        self.assertEqual(one.baseline, full.baseline)
        np.testing.assert_allclose(one.contributions[0], full.contributions[93])
        with self.assertRaises(ValueError):
            attribute(model, x.iloc[:, ::-1])

    def test_rejects_invalid_decompositions(self):
        zeros = np.zeros((2, len(INPUTS) + 1))
        for raw, margin, scores in (
            (zeros[:, :-1], np.zeros(2), np.full(2, 0.5)),
            (zeros + np.nan, np.zeros(2), np.full(2, 0.5)),
            (zeros, np.ones(2), np.full(2, 0.5)),
            (zeros, np.zeros(2), np.zeros(2)),
        ):
            with self.assertRaises(ValueError):
                validate(raw, margin, scores)
        zeros[1, -1] = 1
        with self.assertRaisesRegex(ValueError, "baseline"):
            validate(zeros, np.array([0, 1]), expit([0, 1]))

    def test_term_labels_ranking_and_units(self):
        terms = reasons(np.zeros(9), np.array([-2., 2., 0., 0., 0., 0., 0., 0., 0.]))
        self.assertEqual([t["feature"] for t in terms], INPUTS)
        self.assertEqual([t["direction"] for t in terms[:3]], ["lower", "higher", "neutral"])
        self.assertEqual(display_value("amount_minor", 123456), "$1,234.56")
        self.assertEqual(display_value("event_weekday_utc", 6), "Sunday")
        self.assertEqual(display_value("counterparty_seen_24h", 0), "No")
