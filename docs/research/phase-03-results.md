# Phase 03 · Sparkov Q1 classifier comparison

**XGBoost was selected on validation average precision (AP).** At the unchanged validation cutoff, it caught 233 of 293 simulated fraud cases on the March holdout. Of the 355 alerts, 122 were false positives. Sixty fraud cases were missed.

The [evaluation plan](evaluation-plan.md) was committed at `77e4410` before model fitting. The experiment ran at `fcf791b8519255b7d4554eb6944cbf97ad0eec15` on 2026-12-28 with Python 3.10.11, seed 42 and [pinned dependencies](../../ml_engine/requirements.lock). See the [reproduction guide](../../ml_engine/README.md).

## Population

The [Sparkov Q1 snapshot](../../data_engineering/README.md) contains 173,330 distinct simulated transactions. The source transaction ID and tenant were checked for overlap across partitions. All 1,517 positive examples were retained. The publisher's separate test file was unused.

| Purpose | 2019 dates inclusive | Rows | Fraud cases |
| --- | --- | ---: | ---: |
| Fit | Jan 1–Feb 23 | 91,425 | 886 |
| Select classifier and cutoffs | Feb 24–Mar 13 | 40,697 | 338 |
| Final holdout | Mar 14–31 | 41,208 | 293 |

No sampling, class reweighting, test-time fitting or threshold adjustment was performed. Historical features use the prior receipts available at each decision time. Repeat accounts across dates are allowed. Outcomes are assumed to be immediately available at the close of each split.

## Ranking performance

AP summarizes precision over increases in recall. The holdout prevalence was 0.71%. The interval is the 2.5th to 97.5th percentile from 500 resamples of whole holdout days. Brier score measures squared probability error and is omitted for non-probability scores.

| Method | Validation AP | Test AP | Test AP interval | ROC AUC | Brier |
| --- | ---: | ---: | ---: | ---: | ---: |
| Logistic regression | 0.3968 | 0.3639 | 0.2779–0.4802 | 0.9597 | 0.005595 |
| **XGBoost** | **0.8736** | **0.8299** | 0.7752–0.8858 | 0.9953 | 0.002463 |
| LightGBM | 0.8535 | 0.8255 | 0.7716–0.8785 | 0.9955 | 0.002572 |
| Isolation Forest | 0.3479 | 0.3261 | 0.2216–0.4325 | 0.9161 | — |
| XGBoost plus anomaly signal | 0.8580 | 0.8105 | 0.7498–0.8702 | 0.9940 | — |

The two boosted classifiers performed similarly on the holdout. LightGBM had slightly higher ROC AUC and fixed-cutoff F1. The small AP gap and broad intervals give little evidence for a durable advantage. The selection rule remains validation AP.

## Review workload

The first comparison takes the top 412 scores per method, the same 1% workload rounded down. This is a retrospective ranking comparison. It requires access to an entire split.

| Method | Fraud found | False alerts | Precision | Recall |
| --- | ---: | ---: | ---: | ---: |
| Logistic regression | 177 | 235 | 42.96% | 60.41% |
| XGBoost | 242 | 170 | 58.74% | 82.59% |
| LightGBM | 241 | 171 | 58.50% | 82.25% |
| Isolation Forest | 110 | 302 | 26.70% | 37.54% |
| XGBoost plus anomaly signal | 236 | 176 | 57.28% | 80.55% |

Adding the anomaly signal found six fewer positives than XGBoost alone. Keep the separate anomaly output for research. This experiment does not support using this combination for review prioritization.

The second comparison applies the score cutoffs chosen on validation. Cutoffs below are rounded for display. The stored selection uses full precision.

| Method | Cutoff | Alerts | TP | FP | FN | TN | Precision | Recall | F1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Logistic regression | 0.100601 | 398 | 176 | 222 | 117 | 40,693 | 44.22% | 60.07% | 0.5094 |
| XGBoost | 0.191099 | 355 | 233 | 122 | 60 | 40,793 | 65.63% | 79.52% | 0.7191 |
| LightGBM | 0.183009 | 358 | 235 | 123 | 58 | 40,792 | 65.64% | 80.20% | 0.7220 |
| Isolation Forest | 0.667569 | 426 | 110 | 316 | 183 | 40,599 | 25.82% | 37.54% | 0.3060 |
| XGBoost plus anomaly signal | −0.192614 | 343 | 223 | 120 | 70 | 40,795 | 65.01% | 76.11% | 0.7013 |

The XGBoost validation cutoff generated 406 alerts on validation and 355 on test. A threshold does not guarantee daily review capacity. The assumed 1% budget, equal review costs and immediate labels need independent justification before any operational use. Calibration on real traffic, delayed outcomes, seasonal variation and unseen-account performance remain unverified. No transaction actions are authorized by this benchmark.

## Lineage

- Local run `sparkov-q1-seed42`, MLflow ID `a3221f5fe5e74359a1ad779e87eceebf`.
- Normalized event SHA-256 `1e01fcef37ec5ca31f874aadf9dc5399f6d2fb587a03972c216699bf14047f64`.
- Saved model bundle SHA-256 `d90205f591c79e36f115fe67807dccc9bfc7490a7e31579ba56910d311545e87`.
- Selection SHA-256 `b2d607a1da00c7d5970877eb806f47545864f28b2419a39caadb7b243aa37fed`.

MLflow holds 50 metrics and copies of the bundle, selection and test report. All three copies matched the local artifacts. Reloaded predictions reproduced all 406 validation flags, including 284 positives. File hashes identify this run. Retraining on another machine may produce different bytes.
