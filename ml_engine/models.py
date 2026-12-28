"""Supervised candidates and a separate, unlabeled isolation signal."""

from dataclasses import dataclass

import numpy as np
import pandas as pd
from lightgbm import LGBMClassifier
from scipy.special import logit
from sklearn.ensemble import IsolationForest
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBClassifier

from .data import INPUTS
from .metrics import SEED, evaluate, validation_cutoff

CLASSIFIERS = ("logistic", "xgboost", "lightgbm")
WEIGHT = 0.5


def candidates() -> dict:
    common = dict(n_estimators=180, learning_rate=0.06, max_depth=5, n_jobs=2,
                  random_state=SEED)
    return {
        "logistic": make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000,
                                                                      random_state=SEED)),
        "xgboost": XGBClassifier(**common, tree_method="hist", min_child_weight=5,
                                 objective="binary:logistic"),
        "lightgbm": LGBMClassifier(**common, num_leaves=24, min_child_samples=60,
                                   deterministic=True, force_col_wise=True, verbosity=-1),
    }


@dataclass
class Benchmark:
    classifiers: dict
    detector: IsolationForest
    center: float
    scale: float
    winner: str = ""
    cutoffs: dict | None = None

    @classmethod
    def fit(cls, x: pd.DataFrame, y: np.ndarray):
        if list(x) != INPUTS or set(y) != {0, 1}:
            raise ValueError("expected Sparkov features and both classes")
        models = candidates()
        for estimator in models.values():
            estimator.fit(x, y)
        forest = IsolationForest(n_estimators=150, max_samples=512, n_jobs=2,
                                 random_state=SEED).fit(x)
        anomaly = -forest.score_samples(x)
        if anomaly.std() == 0:
            raise ValueError("no variation in training anomaly scores")
        return cls(models, forest, float(anomaly.mean()), float(anomaly.std()))

    def signals(self, x: pd.DataFrame) -> dict[str, np.ndarray]:
        if list(x) != INPUTS:
            raise ValueError("input feature order changed")
        scores = {name: estimator.predict_proba(x)[:, 1].astype(float)
                  for name, estimator in self.classifiers.items()}
        scores["isolation"] = -self.detector.score_samples(x)
        if self.winner:
            scores["combined"] = self.combine(scores)
        return scores

    def combine(self, scores: dict) -> np.ndarray:
        odds = logit(np.clip(scores[self.winner], 1e-7, 1 - 1e-7))
        return odds + WEIGHT * (scores["isolation"] - self.center) / self.scale

    def select(self, x: pd.DataFrame, y: np.ndarray) -> dict:
        """Call once on validation data. Never adjust the frozen cutoffs on test."""
        if self.winner or self.cutoffs is not None:
            raise ValueError("selection already frozen")
        scores = self.signals(x)
        thresholds = {name: validation_cutoff(s) for name, s in scores.items()}
        metrics = {name: evaluate(y, s, thresholds[name], name in CLASSIFIERS)
                   for name, s in scores.items()}
        self.winner = max(CLASSIFIERS, key=lambda name: metrics[name]["average_precision"])
        combined = self.combine(scores)
        thresholds["combined"] = validation_cutoff(combined)
        metrics["combined"] = evaluate(y, combined, thresholds["combined"], False)
        self.cutoffs = thresholds
        return metrics
