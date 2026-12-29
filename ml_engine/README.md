# Offline ML intelligence and explainability

The [Sparkov benchmark report](../docs/research/phase-03-results.md) records the comparison. XGBoost was selected using validation average precision. This module runs locally and has no online decision endpoint.

## Reproduce the benchmark

Use a Windows x64 checkout with Git and CPython 3.10. The lockfile records the tested environment. From the repository root, create the virtual environment if absent. Use the existing environment if already configured.

```powershell
py -3.10 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --only-binary=:all: -r ml_engine/requirements.lock
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m unittest discover -s ml_engine -t . -v
```

Prepare [Sparkov 2019 Q1](../data_engineering/README.md) under `datasets/sparkov-2019q1/`. The reader checks the normalized input identity and the six pinned CSV hashes as each split is opened. Use the exact Phase 02 exports. The smaller demo is rejected.

Choose a fresh run name for each reproduction. Model fitting reads only training and validation. Holdout evaluation requires a frozen local bundle. Keep the holdout isolated from any new tuning decisions.

```powershell
.\.venv\Scripts\python.exe -m ml_engine train --run reproduce-01
.\.venv\Scripts\python.exe -m ml_engine evaluate --run reproduce-01
.\.venv\Scripts\python.exe -m ml_engine track --run reproduce-01
```

Artifacts remain under `ml_engine/artifacts/<run>/`. The training command writes `benchmark.joblib` and `selection.json` with the validation results, model choice, cutoffs, versions and hashes. Evaluation writes `test.json`. Tracking records the completed comparison in the local MLflow file store at `ml_engine/artifacts/mlruns/` and writes `tracking.json`. No tracking server or credentials are needed. The pinned MLflow release can emit Pydantic deprecation warnings during tests.

Each command protects existing outputs. If a run fails partway through, preserve it for diagnosis and use a fresh name. Load only trusted local joblib files. Checksums detect accidental corruption and do not authenticate a bundle.

## Score a compatible feature batch

```powershell
.\.venv\Scripts\python.exe -m ml_engine score --run reproduce-01 --input datasets/sparkov-2019q1/prepared/validation_features.csv --output ml_engine/artifacts/reproduce-01/scores.csv
```

Supply the complete Phase 02 Sparkov feature schema, one row per transaction. No labels are required. Output contains tenant and event keys, receipt time, the selected supervised score, the Isolation Forest anomaly score, the exploratory combined ranking and a review flag from the validation cutoff. A flag is a research output only. Keep row-level results out of Git.

## Phase 04 · Explain a frozen Sparkov prediction

Use the same environment, trusted run folder and Sparkov exports as above. The selected classifier must be binary XGBoost. The native TreeSHAP implementation in the pinned XGBoost package needs no additional installation. These commands explain the supervised score alone. The separate anomaly and combined ranking outputs have different scales.

For a batch, specify a fresh output directory. Validation is the default split. The reader verifies the pinned feature file and model identity before generating explanations. It never loads the label CSV.

```powershell
.\.venv\Scripts\python.exe -m ml_engine explain --run reproduce-01 --split validation --output ml_engine/artifacts/reproduce-01/shap-validation
```

Open `report.html` locally for the first flagged event and a group comparison. If there are no alerts, it shows the first event. To inspect a specific event, copy its `event_id` from the score CSV and replace `EVENT_ID` below.

```powershell
.\.venv\Scripts\python.exe -m ml_engine explain --run reproduce-01 --split validation --event-id EVENT_ID --output ml_engine/artifacts/reproduce-01/shap-single
```

The event must belong to the requested Sparkov split. The original local run is named `sparkov-q1-seed42`. Use a new directory for each export. Keep event identifiers and detailed reports in ignored storage.

| File | Contents |
| --- | --- |
| `report.html` | Standalone chart with values, signed contributions, model score and review cutoff |
| `transactions.jsonl` | One JSON record per event with input values, sorted SHAP terms, model and snapshot hashes, baseline, margin and review flag |
| `summary.json` | Method, reference, score checks, output checksum and mean absolute and signed contributions for all, flagged and unflagged events |

Add the nine signed terms to the baseline in log odds. Apply the logistic function to recover the score. Positive terms raise the model output and negative terms lower it. Nearby features can share credit. The terms are model attributions and cannot establish causation. See [validation findings and limitations](../docs/research/phase-04-results.md).

## Model and feature conventions

- Use amount, UTC hour and weekday, counts and sums over one and 24 hours, distinct counterparties and prior counterparty presence. Restrict inputs to these nine columns in a fixed order. Exclude IDs, receipt timestamps, currency, missing-device and device-history indicators and receipt delay. The last four are constant on this snapshot.
- The baseline fits a standard scaler and logistic regression on training rows. Both boosted candidates use 180 trees, learning rate 0.06, maximum depth 5 and two CPU threads. See [model definitions](models.py) for the differing leaf constraints.
- Isolation Forest fits 150 trees with 512 training observations per tree without using labels. Negate its raw sample scores so larger values represent greater isolation. For the exploratory combination, add half the standardized anomaly score to the selected classifier's log odds. Clip input probabilities to the range from 0.0000001 to 0.9999999 before taking log odds. Fit the anomaly mean and standard deviation on training data.
- The [evaluation protocol](../docs/research/evaluation-plan.md) defines AP, review capacity, tie handling and uncertainty. Keep anomaly scores separate from supervised scores. Neither proves fraud.
