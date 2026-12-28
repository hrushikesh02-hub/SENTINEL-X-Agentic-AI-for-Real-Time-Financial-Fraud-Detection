"""Train, freeze and evaluate the offline Sparkov benchmark."""

import json
import platform
import subprocess
from importlib.metadata import version
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from data_engineering.pipeline import digest
from .data import DATA, INPUTS, KEYS, ROOT, WINDOWS, check_manifest, load, matrix
from .metrics import BOOTSTRAPS, SEED, ap_interval, evaluate
from .models import Benchmark, CLASSIFIERS, WEIGHT

ARTIFACTS = ROOT / "ml_engine" / "artifacts"
PACKAGES = ("numpy", "scipy", "pandas", "scikit-learn", "xgboost", "lightgbm",
            "joblib", "mlflow-skinny")


def save(path: Path, content: dict) -> None:
    text = json.dumps(content, indent=2, sort_keys=True, allow_nan=False)
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(text + "\n")


def read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def freeze(folder: Path) -> dict:
    manifest = check_manifest(DATA)
    train = load(DATA, "train")
    validation = load(DATA, "validation")
    folder.mkdir(parents=True, exist_ok=False)
    model = Benchmark.fit(train.x, train.y)
    validation_metrics = model.select(validation.x, validation.y)
    bundle = folder / "benchmark.joblib"
    joblib.dump(model, bundle, compress=3)
    # Confirm the serialized model before allowing a holdout read.
    restored = joblib.load(bundle)
    sample = validation.x.iloc[:256]
    reference = model.signals(sample)
    for name, values in restored.signals(sample).items():
        np.testing.assert_allclose(values, reference[name], rtol=1e-7, atol=1e-9)
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    source = Path(__file__).parent
    info = {
        "git_revision": revision,
        "code_sha256": {p.name: digest(p) for p in source.glob("*.py")},
        "python": platform.python_version(),
        "versions": {name: version(name) for name in PACKAGES},
        "input_sha256": manifest["input_sha256"], "split_sha256": manifest["output_sha256"],
        "schema_version": manifest["schema_version"], "feature_version": manifest["feature_version"],
        "inputs": INPUTS, "windows": WINDOWS, "seed": SEED, "review_fraction": 0.01,
        "anomaly_weight": WEIGHT, "anomaly_mean": model.center, "anomaly_std": model.scale,
        "bootstraps": BOOTSTRAPS, "winner": model.winner, "cutoffs": model.cutoffs,
        "model_sha256": digest(bundle), "validation": validation_metrics,
        "training_fraud": int(train.y.sum()), "validation_fraud": int(validation.y.sum()),
    }
    save(folder / "selection.json", info)
    return info


def restore(folder: Path) -> Benchmark:
    # Joblib files must come from a trusted local run. Hashes detect accidental changes.
    info = read(folder / "selection.json")
    bundle = folder / "benchmark.joblib"
    if (digest(bundle) != info["model_sha256"] or info["inputs"] != INPUTS
            or info["anomaly_weight"] != WEIGHT):
        raise ValueError("incompatible or damaged benchmark")
    model = joblib.load(bundle)
    if info["winner"] != model.winner or info["cutoffs"] != model.cutoffs:
        raise ValueError("selection differs from the saved model")
    return model


def holdout(folder: Path) -> dict:
    path = folder / "test.json"
    if path.exists():
        raise FileExistsError("holdout report already exists")
    model = restore(folder)
    check_manifest(DATA)
    test = load(DATA, "test")
    results = {}
    for name, scores in model.signals(test.x).items():
        row = evaluate(test.y, scores, model.cutoffs[name], name in CLASSIFIERS)
        row["ap_interval"] = ap_interval(test.y, scores, test.days)
        results[name] = row
    report = {"rows": len(test.y), "fraud": int(test.y.sum()), "methods": results,
              "selection_sha256": digest(folder / "selection.json")}
    save(path, report)
    return report


def score(folder: Path, features: Path, output: Path) -> None:
    model = restore(folder)
    frame = pd.read_csv(features, dtype={k: str for k in KEYS})
    scores = model.signals(matrix(frame))
    result = frame[KEYS + ["received_at"]].copy()
    result["supervised_score"] = scores[model.winner]
    result["anomaly_score"] = scores["isolation"]
    result["combined_rank_score"] = scores["combined"]
    result["review_candidate"] = scores[model.winner] >= model.cutoffs[model.winner]
    result.to_csv(output, index=False, mode="x", lineterminator="\n")


def track(folder: Path) -> str:
    """Log a completed experiment locally without sending data to a remote tracker."""
    from mlflow.tracking import MlflowClient

    info = read(folder / "selection.json")
    test = read(folder / "test.json")
    if test["selection_sha256"] != digest(folder / "selection.json"):
        raise ValueError("mismatched reports")
    if (folder / "tracking.json").exists():
        raise FileExistsError("already tracked")
    client = MlflowClient(tracking_uri=(ARTIFACTS / "mlruns").as_uri())
    name = "sparkov-2019q1"
    experiment = client.get_experiment_by_name(name)
    eid = experiment.experiment_id if experiment else client.create_experiment(name)
    run_id = client.create_run(eid, run_name=folder.name).info.run_id
    try:
        for key in ("git_revision", "input_sha256", "feature_version", "seed", "winner",
                    "review_fraction", "anomaly_weight", "model_sha256"):
            client.log_param(run_id, key, info[key])
        for split, report in (("validation", info["validation"]), ("test", test["methods"])):
            for method, metrics in report.items():
                prefix = f"{split}.{method}."
                for key in ("average_precision", "roc_auc"):
                    client.log_metric(run_id, prefix + key, metrics[key])
                for key in ("precision", "recall", "f1"):
                    client.log_metric(run_id, prefix + key, metrics["frozen"][key])
        for filename in ("selection.json", "test.json", "benchmark.joblib"):
            client.log_artifact(run_id, str(folder / filename))
    except Exception:
        client.set_terminated(run_id, "FAILED")
        raise
    client.set_terminated(run_id)
    save(folder / "tracking.json", {"experiment_id": eid, "run_id": run_id})
    return run_id
