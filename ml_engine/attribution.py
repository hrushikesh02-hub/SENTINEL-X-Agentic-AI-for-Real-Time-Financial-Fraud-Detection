"""Exact XGBoost TreeSHAP contributions for the frozen supervised score."""

from dataclasses import dataclass

import numpy as np
import pandas as pd
import xgboost as xgb
from scipy.special import expit

from .data import INPUTS

MARGIN_TOLERANCE = 5e-5
SCORE_TOLERANCE = 1e-5
DISPLAY = {
    "amount_minor": "Payment amount",
    "event_hour_utc": "Hour of payment (UTC)",
    "event_weekday_utc": "Day of week (UTC)",
    "count_1h": "Earlier payments in 1 hour",
    "sum_minor_1h": "Earlier spending in 1 hour",
    "count_24h": "Earlier payments in 24 hours",
    "sum_minor_24h": "Earlier spending in 24 hours",
    "distinct_counterparties_24h": "Distinct merchants in 24 hours",
    "counterparty_seen_24h": "Merchant seen in prior 24 hours",
}


def display_value(name: str, value: int) -> str:
    if name == "amount_minor" or name.startswith("sum_minor_"):
        return f"${value // 100:,}.{value % 100:02d}"
    if name == "event_hour_utc":
        return f"{value:02d}:00–{value:02d}:59"
    if name == "event_weekday_utc":
        return ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")[value]
    if name == "counterparty_seen_24h":
        return "Yes" if value else "No"
    return str(value)


@dataclass(frozen=True)
class Attributions:
    baseline: float
    contributions: np.ndarray
    margins: np.ndarray
    scores: np.ndarray
    max_margin_error: float
    max_score_error: float


def validate(raw: np.ndarray, margins: np.ndarray, scores: np.ndarray) -> Attributions:
    """Check both the additive output and the classifier score for every row."""
    if (not len(scores) or scores.ndim != 1 or margins.shape != scores.shape
            or raw.shape != (len(scores), len(INPUTS) + 1)):
        raise ValueError("unexpected binary SHAP dimensions")
    if not all(np.isfinite(arr).all() for arr in (raw, margins, scores)):
        raise ValueError("non-finite model output")
    baseline = float(raw[0, -1])
    if not np.all(raw[:, -1] == baseline):
        raise ValueError("expected one constant TreeSHAP baseline")
    reconstructed = raw.sum(axis=1, dtype=np.float64)
    margin_error = float(np.max(np.abs(reconstructed - margins)))
    score_error = float(np.max(np.abs(expit(reconstructed) - scores)))
    if margin_error > MARGIN_TOLERANCE or score_error > SCORE_TOLERANCE:
        raise ValueError("SHAP contributions failed to reproduce model output")
    return Attributions(baseline, raw[:, :-1], margins, scores, margin_error, score_error)


def attribute(classifier: xgb.XGBClassifier, x: pd.DataFrame) -> Attributions:
    if x.empty or list(x) != INPUTS:
        raise ValueError("expected nonempty ordered Phase 03 inputs")
    booster = classifier.get_booster()
    if (classifier.objective != "binary:logistic" or booster.feature_names != INPUTS
            or not np.array_equal(classifier.classes_, [0, 1])):
        raise ValueError("expected the binary Sparkov XGBoost model")
    samples = xgb.DMatrix(x, nthread=2)
    raw = booster.predict(samples, pred_contribs=True, approx_contribs=False)
    margins = booster.predict(samples, output_margin=True)
    scores = classifier.predict_proba(x)[:, 1].astype(float)
    return validate(raw.astype(float), margins.astype(float), scores)


def reasons(values: np.ndarray, contributions: np.ndarray) -> list[dict]:
    """Keep every term and break magnitude ties in original feature order."""
    result = []
    for i in np.argsort(-np.abs(contributions), kind="stable"):
        name = INPUTS[i]
        value = int(values[i])
        delta = float(contributions[i])
        result.append({
            "feature": name, "value": value, "display_value": display_value(name, value),
            "shap_log_odds": delta,
            "direction": "higher" if delta > 0 else "lower" if delta < 0 else "neutral",
        })
    return result


def importance(contributions: np.ndarray) -> list[dict]:
    if not len(contributions):
        return []
    magnitude = np.abs(contributions).mean(axis=0)
    return [
        {"feature": INPUTS[i], "mean_abs_shap": float(magnitude[i]),
         "mean_shap": float(contributions[:, i].mean())}
        for i in np.argsort(-magnitude, kind="stable")
    ]
