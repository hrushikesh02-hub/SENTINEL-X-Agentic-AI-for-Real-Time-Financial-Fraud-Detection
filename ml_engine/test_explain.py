import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
from scipy.special import expit

from data_engineering.pipeline import digest
from ml_engine.explain import explain
from ml_engine.test_attribution import fixture
from ml_engine.test_data import example


class ExplanationTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.output = self.folder / "result"
        classifier, _ = fixture()
        self.frame = example()
        self.frame["amount_minor"] = [1, 100]
        self.bundle = SimpleNamespace(classifiers={"xgboost": classifier},
                                      cutoffs={"xgboost": 0.5})
        manifest = {"feature_version": "1", "schema_version": "1", "input_sha256": "data",
                    "output_sha256": {"validation_features.csv": "features"}}
        self.info = {"winner": "xgboost", "git_revision": "abc", "model_sha256": "model",
                     "feature_version": "1", "schema_version": "1", "input_sha256": "data",
                     "split_sha256": manifest["output_sha256"]}
        (self.folder / "selection.json").write_text(json.dumps(self.info))
        for name, value in (("restore", self.bundle), ("check_manifest", manifest),
                            ("verified_csv", self.frame)):
            mock = patch("ml_engine.explain." + name, return_value=value)
            setattr(self, name, mock.start())
            self.addCleanup(mock.stop)

    def test_batch_without_labels_and_atomic_outputs(self):
        summary = explain(self.folder, self.output)
        self.assertEqual(self.verified_csv.call_count, 1)
        self.assertEqual(self.verified_csv.call_args.args[1], "validation_features.csv")
        self.assertEqual(summary["review_candidates"], 1)
        self.assertEqual(summary["rows"], 2)
        html = (self.output / "report.html").read_text(encoding="utf-8")
        self.assertIn("First flagged event · b", html)
        self.assertIn("Mean absolute contribution", html)
        self.assertIn("Flagged for review", html)
        path = self.output / "transactions.jsonl"
        self.assertEqual(summary["transactions_sha256"], digest(path))
        rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
        self.assertEqual([r["event_id"] for r in rows], ["a", "b"])
        for row in rows:
            self.assertNotIn("label", row)
            self.assertEqual(row["model_sha256"], "model")
            self.assertEqual(len(row["terms"]), 9)
            total = sum(t["shap_log_odds"] for t in row["terms"])
            self.assertAlmostEqual(expit(total + row["baseline_log_odds"]),
                                   row["supervised_score"], places=5)
        with self.assertRaises(FileExistsError):
            explain(self.folder, self.output)

    def test_single_event_and_threshold_equality(self):
        self.bundle.cutoffs["xgboost"] = float(
            self.bundle.classifiers["xgboost"].predict_proba(fixture()[1].iloc[[99]])[0, 1]
        )
        summary = explain(self.folder, self.output, event_id="b")
        self.assertEqual(summary["rows"], 1)
        self.assertEqual(summary["unflagged"], [])
        self.assertEqual(summary["all"], summary["flagged"])
        self.assertTrue(np.isfinite(summary["max_score_error"]))

    def test_missing_or_incompatible_snapshot(self):
        with self.assertRaisesRegex(ValueError, "matching event"):
            explain(self.folder, self.output, event_id="missing")
        for key, value in (("winner", "lightgbm"), ("feature_version", "2"),
                           ("split_sha256", {})):
            (self.folder / "selection.json").write_text(json.dumps({**self.info, key: value}))
            with self.assertRaisesRegex(ValueError, "matching frozen"):
                explain(self.folder, self.output)
        self.assertFalse(self.output.exists())

    def test_failure_does_not_publish_partial_rows(self):
        with patch("ml_engine.explain.record", side_effect=[{}, ValueError("invalid row")]):
            with self.assertRaisesRegex(ValueError, "invalid row"):
                explain(self.folder, self.output)
        self.assertFalse(self.output.exists())
        self.assertFalse(list(self.folder.glob(".explaining-*")))

    def test_escapes_displayed_identifiers_and_handles_no_alerts(self):
        self.frame.loc[0, "event_id"] = "<script>"
        self.bundle.cutoffs["xgboost"] = 1.0
        summary = explain(self.folder, self.output, event_id="<script>")
        self.assertFalse(summary["flagged"])
        html = (self.output / "report.html").read_text(encoding="utf-8")
        self.assertIn("&lt;script&gt;", html)
        self.assertNotIn("<script>", html)
        self.assertIn("Below review cutoff", html)
        self.assertNotIn("Mean absolute contribution", html)
