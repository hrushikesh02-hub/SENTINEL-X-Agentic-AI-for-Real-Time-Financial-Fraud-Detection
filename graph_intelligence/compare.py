"""Validation-only comparison on the same payment edges as the Neo4j projection."""

import json
from itertools import takewhile

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score

from data_engineering.contract import timestamp
from ml_engine.data import DATA, KEYS, WINDOWS, check_manifest, load, verified_csv
from ml_engine.metrics import BOOTSTRAPS, SEED, counts, ranking
from ml_engine.models import candidates
from .history import GRAPH_FEATURES, features
from .payments import SOURCE, Payment, snapshot


def inputs(edges: list[Payment]) -> pd.DataFrame:
    """Build the temporal graph locally and align by unique ID, never raw CSV position."""
    cutoff = int(timestamp(WINDOWS["test"][0] + "T00:00:00Z").timestamp())
    earlier = takewhile(lambda p: p.received_at < cutoff, edges)
    rows = [(p.tenant, p.event_id, *values.values()) for p, values in features(earlier)]
    return pd.DataFrame(rows, columns=[*KEYS, *GRAPH_FEATURES]).set_index(KEYS, verify_integrity=True)


def pair_interval(y, base, graph, days, repeats=BOOTSTRAPS):
    """Resample the same days for both AP estimates in each pair."""
    rng = np.random.default_rng(SEED)
    groups = [np.flatnonzero(days == d) for d in np.unique(days)]
    differences = []
    for _ in range(repeats):
        idx = np.concatenate([groups[i] for i in rng.integers(len(groups), size=len(groups))])
        if y[idx].sum():
            differences.append(average_precision_score(y[idx], graph[idx])
                               - average_precision_score(y[idx], base[idx]))
    return np.quantile(differences, [0.025, 0.975]).tolist()


def summary(y, scores):
    selected = np.zeros(len(y), dtype=bool)
    selected[ranking(scores)[:len(y) // 100]] = True
    return {"ap": float(average_precision_score(y, scores)), **counts(y, selected)}


def compare() -> dict:
    check_manifest(DATA)
    graph = inputs(snapshot())
    train, validation = (load(DATA, split) for split in ("train", "validation"))
    if len(graph) != len(train.y) + len(validation.y):
        raise ValueError("unexpected historical graph coverage")

    def extend(split, x):
        keys = verified_csv(DATA, split + "_features.csv")[KEYS]
        joined = keys.join(graph, on=KEYS, validate="one_to_one")
        if joined.isna().any().any():
            raise ValueError("missing graph features")
        return pd.concat([x, joined[list(GRAPH_FEATURES)]], axis=1)

    def fit_score(x, v):
        model = candidates()["xgboost"].fit(x, train.y)
        return model.predict_proba(v)[:, 1].astype(float)

    baseline = fit_score(train.x, validation.x)
    augmented = fit_score(extend("train", train.x), extend("validation", validation.x))
    base = summary(validation.y, baseline)
    enhanced = summary(validation.y, augmented)
    return {
        "source_sha256": SOURCE, "seed": SEED, "train_rows": len(train.y),
        "validation_rows": len(validation.y), "added_inputs": GRAPH_FEATURES,
        "baseline": base, "with_graph": enhanced, "ap_delta": enhanced["ap"] - base["ap"],
        "paired_day_interval": pair_interval(validation.y, baseline, augmented, validation.days),
        "resamples": BOOTSTRAPS,
    }


if __name__ == "__main__":
    print(json.dumps(compare(), indent=2))
