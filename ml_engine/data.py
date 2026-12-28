"""Read only pinned Sparkov exports. Keep join metadata out of model inputs."""

import hashlib
import io
import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from data_engineering.features import FEATURES

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "datasets" / "sparkov-2019q1" / "prepared"
EVENTS = "1e01fcef37ec5ca31f874aadf9dc5399f6d2fb587a03972c216699bf14047f64"
WINDOWS = {
    "train": ("2019-01-01", "2019-02-24", 91425),
    "validation": ("2019-02-24", "2019-03-14", 40697),
    "test": ("2019-03-14", "2019-04-01", 41208),
}
HASHES = {
    "train_features.csv": "d75b95aa342706298361bd2d8fb69e432c5ff72366384b5cbf092ee039d613e7",
    "train_labels.csv": "1502bdd09530915e0175d4d907bd669ab0f99cd03c678d86d7240c5f6a9a9c97",
    "validation_features.csv": "fadc3e74eb7237ad98e5f8a33c1ac8f0cfc5a9530418670a527929a4b0aad9bc",
    "validation_labels.csv": "08fc709eb454fd56e6185ed0fe7f1f768bd994d2e6c6be33329ffee1239869f9",
    "test_features.csv": "2b65871592d3aa814947157a5c9cb06b46e2d89f7ed006ad2f0bf3b5568de066",
    "test_labels.csv": "4aec09f058c786072f1ffaf4ad2d4f84c013dac439701db5be6a06be9074998a",
}
KEYS = ["tenant_id", "event_id"]
CONSTANTS = {"currency": "USD", "receipt_delay_seconds": 0, "device_missing": 1,
             "device_seen_24h": 0}
INPUTS = [
    "amount_minor", "event_hour_utc", "event_weekday_utc", "count_1h",
    "sum_minor_1h", "count_24h", "sum_minor_24h",
    "distinct_counterparties_24h", "counterparty_seen_24h",
]


@dataclass
class Split:
    x: pd.DataFrame
    y: np.ndarray
    days: np.ndarray


def check_manifest(folder: Path) -> dict:
    m = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    if (m["source"]["source_id"] != "sparkov-v1-2019q1" or m["input_sha256"] != EVENTS
            or m["output_sha256"] != HASHES or m["input_rows"] != 173330
            or m["schema_version"] != "1" or m["feature_version"] != "1"
            or m["feature_columns"] != list(FEATURES) or m["join_keys"] != KEYS
            or m["cutoffs_exclusive_utc"] != {
                "validation_start": "2019-02-24T00:00:00Z",
                "test_start": "2019-03-14T00:00:00Z", "as_of": "2019-04-01T00:00:00Z",
            }):
        raise ValueError("expected the pinned Phase 02 Sparkov Q1 snapshot")
    return m


def verified_csv(folder: Path, name: str) -> pd.DataFrame:
    raw = (folder / name).read_bytes()
    if hashlib.sha256(raw).hexdigest() != HASHES[name]:
        raise ValueError(f"checksum mismatch for {name}")
    return pd.read_csv(io.BytesIO(raw), dtype={k: str for k in KEYS})


def matrix(frame: pd.DataFrame) -> pd.DataFrame:
    if list(frame) != [*KEYS, "received_at", *FEATURES] or frame.isna().any().any():
        raise ValueError("invalid feature schema or missing value")
    if frame.duplicated(KEYS).any() or not frame["tenant_id"].eq("sparkov").all():
        raise ValueError("duplicate or invalid Sparkov key")
    for name, expected in CONSTANTS.items():
        if not frame[name].eq(expected).all():
            raise ValueError(f"unsupported value for {name}")
    x = frame[INPUTS]
    if not all(pd.api.types.is_integer_dtype(t) for t in x.dtypes) or (x < 0).any().any():
        raise ValueError("expected non-negative integer features")
    if ((x.amount_minor == 0).any() or (x.event_hour_utc > 23).any()
            or (x.event_weekday_utc > 6).any() or (x.counterparty_seen_24h > 1).any()):
        raise ValueError("invalid feature range")
    return x


def load(folder: Path, split: str) -> Split:
    start, end, size = WINDOWS[split]
    frame = verified_csv(folder, f"{split}_features.csv")
    labels = verified_csv(folder, f"{split}_labels.csv")
    x = matrix(frame)
    if (list(labels) != [*KEYS, "label"] or not labels[KEYS].equals(frame[KEYS])
            or not labels.label.isin([0, 1]).all() or labels.label.nunique() != 2):
        raise ValueError("missing, misaligned or invalid targets")
    times = pd.to_datetime(frame.received_at, utc=True)
    if (len(x) != size or not times.is_monotonic_increasing
            or times.min() < pd.Timestamp(start, tz="UTC")
            or times.max() >= pd.Timestamp(end, tz="UTC")):
        raise ValueError(f"invalid {split} receipt window")
    return Split(x, labels.label.to_numpy(dtype=np.int8), times.dt.dayofyear.to_numpy())
