# Research questions and evaluation plan

**Phase 03 protocol.** The [Sparkov 2019 Q1 benchmark](../../data_engineering/README.md) uses simulated outcomes with an assumed zero reporting delay. Keep the publisher's test file untouched. The 9,000-event demo uses random outcomes for pipeline checks only.

## Phase 05 graph feature comparison

Use the same January 1–February 23 training rows and February 24–March 13 validation rows as Phase 03. Keep the March holdout sealed. Compare the nine-input XGBoost baseline with the same seed, hyperparameters and rows plus six merchant graph features. These count payments and distinct cards in the prior hour and day, sum prior daily merchant volume in cents and count previous daily payments for the same card and merchant. Exclude the current receipt group and never use labels in the graph.

Report validation AP and precision and recall at 406 reviews. Use 500 paired whole-day resamples to describe uncertainty in the AP difference. This exploratory comparison reuses validation data. Keep the frozen Phase 03 model and cutoff unchanged regardless of the result.

## Frozen Phase 03 evaluation design

1. Include all 173,330 events. Fit only on Jan 1–Feb 23 (91,425). Select on Feb 24–Mar 13 (40,697). Reserve Mar 14–31 (41,208) for one final comparison. Preserve natural prevalence. Immediate labels are a retrospective assumption and could overstate operational readiness.
2. Use nine varying numerical inputs from feature v1. Exclude identifiers, receipt timestamps, currency, receipt delay and device indicators. Preserve observable account history from Phase 02. Fit transformations on training data only. Use seed 42.
3. Compare standardized logistic regression, XGBoost and LightGBM by validation average precision (AP). Prefer the first in that order on an exact tie. Freeze the winner without refitting. Evaluate Isolation Forest separately with larger scores indicating greater isolation.
4. Add half a training-standardized anomaly score to the winner's clipped log odds for one exploratory ranking. It has no probability interpretation. Compare with the frozen winner at equal capacity. Do not promote it using test results.
5. Assume equal review effort and equal value per detected case. No monetary loss estimates. Rank the top 1% of a split (round down, stable input order for ties) as a workload assumption. Report precision and recall there. Also freeze a score cutoff per method at the validation budget, excluding a boundary tie if including it would exceed capacity. Report actual alert counts, false positives, missed cases, precision, recall and F1 at that unchanged cutoff on test. A fixed cutoff can drift from the 1% budget.
6. Report AP, ROC AUC, and Brier score for probability outputs. Estimate test AP uncertainty with 500 seeded resamples of whole receipt days, using the 2.5th and 97.5th percentiles. The 18-day sample and repeated accounts limit generalization. This interval describes the fixed model on the observed days, excluding fitting uncertainty.

| Question | Comparison | Evidence to retain |
| --- | --- | --- |
| Does anomaly detection add useful signal? | Supervised baseline versus combined signals | Precision and recall at a fixed review capacity |
| Do graph features add information? | Identical temporal split with and without graph features | Alert yield and graph freshness at decision time |
| Does retrieval support case review? | Structured evidence alone versus structured and textual evidence | Citation correctness, coverage and unsupported claims |

Before an experiment, define the label delay, eligible population, review capacity and cost assumptions. Freeze a chronological holdout, exclude future edges and report uncertainty. Record dataset and feature versions, seeds, code revision and exclusions. Leave the holdout untouched during threshold selection.
