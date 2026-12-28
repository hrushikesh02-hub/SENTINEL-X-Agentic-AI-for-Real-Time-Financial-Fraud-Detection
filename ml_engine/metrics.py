"""Rare-event ranking and validation-frozen operating points."""

import numpy as np
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score

SEED = 42
BOOTSTRAPS = 500


def ranking(scores: np.ndarray) -> np.ndarray:
    if scores.ndim != 1 or not np.isfinite(scores).all():
        raise ValueError("invalid score vector")
    return np.argsort(-scores, kind="stable")


def validation_cutoff(scores: np.ndarray) -> float:
    """Include only whole score groups that fit the validation review budget."""
    ordered = scores[ranking(scores)]
    k = len(scores) // 100
    if not k:
        raise ValueError("too few rows for a 1% budget")
    if ordered[k - 1] == ordered[k]:
        return float(np.nextafter(float(ordered[k]), np.inf))
    return float(ordered[k - 1])


def counts(y: np.ndarray, alerts: np.ndarray) -> dict:
    tp = int(y[alerts].sum())
    fp = int(alerts.sum()) - tp
    fn = int(y.sum()) - tp
    return {
        "alerts": tp + fp, "tp": tp, "fp": fp, "fn": fn, "tn": len(y) - tp - fp - fn,
        "precision": tp / max(1, tp + fp), "recall": tp / max(1, tp + fn),
        "f1": 2 * tp / max(1, 2 * tp + fp + fn),
    }


def evaluate(y: np.ndarray, scores: np.ndarray, cutoff: float, probability: bool) -> dict:
    order = ranking(scores)
    alerts = np.zeros(len(y), dtype=bool)
    alerts[order[:len(y) // 100]] = True
    metrics = {
        "average_precision": float(average_precision_score(y, scores)),
        "roc_auc": float(roc_auc_score(y, scores)),
        "top_1pct": counts(y, alerts),
        "frozen": counts(y, scores.astype(float) >= cutoff),
    }
    if probability:
        metrics["brier"] = float(brier_score_loss(y, scores))
    return metrics


def ap_interval(y: np.ndarray, scores: np.ndarray, days: np.ndarray,
                repeats: int = BOOTSTRAPS) -> list[float]:
    """Bootstrap complete days. Aggregate tied scores before integrating precision."""
    order = ranking(scores)
    group = np.r_[0, np.flatnonzero(np.diff(scores[order])) + 1]
    unique, inverse = np.unique(days[order], return_inverse=True)
    rng = np.random.default_rng(SEED)
    areas = []
    truth = y[order]
    for _ in range(repeats):
        sample = rng.integers(len(unique), size=len(unique))
        weight = np.bincount(sample, minlength=len(unique))[inverse]
        positives = np.add.reduceat(weight * truth, group)
        cumulative = np.cumsum(positives)
        if cumulative[-1]:
            total = np.cumsum(np.add.reduceat(weight, group))
            precision = cumulative / np.maximum(total, 1)
            areas.append(float((precision * positives).sum() / cumulative[-1]))
    return np.quantile(areas, [0.025, 0.975]).tolist()
