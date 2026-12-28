# Research questions and evaluation plan

**Proposed study design.** The [Sparkov 2019 Q1 benchmark](../../data_engineering/README.md) uses simulated source outcomes with an assumed zero reporting delay. Reserve March 14–31 for the local holdout. Keep the publisher's test file untouched. The 9,000-event demo uses random outcomes for pipeline checks only. No model has been trained or evaluated.

| Question | Comparison | Evidence to retain |
| --- | --- | --- |
| Does anomaly detection add useful signal? | Supervised baseline versus combined signals | Precision and recall at a fixed review capacity |
| Do graph features add information? | Identical temporal split with and without graph features | Alert yield and graph freshness at decision time |
| Does retrieval support case review? | Structured evidence alone versus structured and textual evidence | Citation correctness, coverage and unsupported claims |

Before an experiment, define the label delay, eligible population, review capacity and cost assumptions. Freeze a chronological holdout, exclude future edges and report uncertainty. Record dataset and feature versions, seeds, code revision and exclusions. Leave the holdout untouched during threshold selection.
