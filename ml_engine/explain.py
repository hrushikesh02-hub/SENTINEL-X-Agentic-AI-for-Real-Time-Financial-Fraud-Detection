"""Produce model-linked explanations without reading a target or fitting a model."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import xgboost as xgb

from data_engineering.pipeline import digest
from .attribution import (MARGIN_TOLERANCE, SCORE_TOLERANCE, Attributions, attribute,
                          importance, reasons)
from .data import DATA, INPUTS, KEYS, WINDOWS, check_manifest, matrix, verified_csv
from .experiment import read, restore, save
from .report import render


def explain(folder: Path, output: Path, split: str = "validation",
            event_id: str | None = None) -> dict:
    if output.exists() or output.is_symlink():
        raise FileExistsError("choose a new explanation directory")
    if split not in WINDOWS:
        raise ValueError("unknown Sparkov split")
    manifest = check_manifest(DATA)
    selection = folder / "selection.json"
    info = read(selection)
    if (info["winner"] != "xgboost" or info["feature_version"] != manifest["feature_version"]
            or info["schema_version"] != manifest["schema_version"]
            or info["input_sha256"] != manifest["input_sha256"]
            or info["split_sha256"] != manifest["output_sha256"]):
        raise ValueError("expected a matching frozen Sparkov XGBoost selection")
    model = restore(folder)
    cutoff = model.cutoffs["xgboost"]
    if not 0 <= cutoff <= 1:
        raise ValueError("invalid supervised score cutoff")
    filename = f"{split}_features.csv"
    frame = verified_csv(DATA, filename)
    if event_id is not None:
        frame = frame.loc[frame.event_id == event_id]
        if len(frame) != 1:
            raise ValueError("expected exactly one matching event in this split")
    x = matrix(frame)
    result = attribute(model.classifiers["xgboost"], x)
    flagged = result.scores >= cutoff
    summary = {
        "format_version": 1, "method": "XGBoost exact TreeSHAP",
        "reference": "Training path cover stored in the fitted trees",
        "scale": "log odds of class 1", "xgboost_version": xgb.__version__,
        "run": folder.name, "training_revision": info["git_revision"],
        "model_sha256": info["model_sha256"], "selection_sha256": digest(selection),
        "feature_version": info["feature_version"], "split": split,
        "features_sha256": info["split_sha256"][filename],
        "inputs": INPUTS, "rows": len(frame), "review_candidates": int(flagged.sum()),
        "cutoff": cutoff, "baseline_log_odds": result.baseline,
        "max_margin_error": result.max_margin_error, "margin_tolerance": MARGIN_TOLERANCE,
        "max_score_error": result.max_score_error, "score_tolerance": SCORE_TOLERANCE,
        "all": importance(result.contributions),
        "flagged": importance(result.contributions[flagged]),
        "unflagged": importance(result.contributions[~flagged]),
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent, prefix=".explaining-") as tmp:
        stage = Path(tmp) / "result"
        stage.mkdir()
        path = stage / "transactions.jsonl"
        example = int(np.argmax(flagged))  # First flagged row, or the first row if none qualify.
        identities = frame[KEYS + ["received_at"]].itertuples(index=False, name=None)
        with path.open("x", encoding="utf-8", newline="\n") as stream:
            for i, (key, values) in enumerate(zip(identities, x.to_numpy(), strict=True)):
                row = record(key, values, result, i, summary)
                if i == example:
                    render(stage / "report.html", summary, row)
                stream.write(json.dumps(row, allow_nan=False, ensure_ascii=False) + "\n")
        summary["transactions_sha256"] = digest(path)
        save(stage / "summary.json", summary)
        stage.rename(output)
    return summary


def record(key: tuple, values: np.ndarray, result: Attributions, i: int,
           summary: dict) -> dict:
    tenant, event, receipt = key
    return {
        "tenant_id": tenant, "event_id": event, "received_at": receipt,
        "model_sha256": summary["model_sha256"], "feature_version": summary["feature_version"],
        "selection_sha256": summary["selection_sha256"],
        "features_sha256": summary["features_sha256"],
        "supervised_score": float(result.scores[i]), "cutoff": summary["cutoff"],
        "review_candidate": bool(result.scores[i] >= summary["cutoff"]),
        "baseline_log_odds": result.baseline, "margin_log_odds": float(result.margins[i]),
        "terms": reasons(values, result.contributions[i]),
    }
