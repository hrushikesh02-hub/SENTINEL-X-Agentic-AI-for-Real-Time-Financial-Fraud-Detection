# Phase 05 · Sparkov payment graph

**Six historical merchant features found three additional simulated fraud cases at the same review budget.** The estimated gain in average precision was small, and the uncertainty interval includes zero. The original model remains in use. The graph also provides a way to inspect historical connections independently of classifier performance.

## What the graph represents

The local Neo4j Community 5.26.35 projection contains 930 card aliases, 693 merchant aliases and 173,330 directed payments. The last receipt is 2019-03-31 23:59:48 UTC. The graph is a historical snapshot of the [Sparkov Q1 source](../../data_engineering/README.md). A card alias need not correspond to a distinct person. This dataset does not establish device sharing or direct transfers between cardholders.

The importer compared every payment, both endpoints, amounts, currency and timestamps with the normalized source. Replaying the completed snapshot added zero payments. Live neighborhood checks matched direct source calculations over one hour, 24 hours and seven days. The earliest payment had no prior history.

## A traceable example

The [Phase 04 example](phase-04-results.md) was a $323.65 payment at 01:56:32 UTC on February 24. Looking back exactly seven days, with the payment itself excluded, the merchant received 12 payments totaling $932.05 from 11 different cards. The selected card had made none of them.

The selected card and the highest-ranked other card had four merchants in common in that window. The [local report command](../../graph_intelligence/README.md) shows up to three such paths with the original payment IDs and timestamps. A common shopping destination can connect unrelated people. This observation warrants context and does not establish coordination or an illicit transfer.

## Validation comparison

The [comparison plan](evaluation-plan.md) was recorded at `8aa8a06`. Both variants fit the Phase 03 XGBoost configuration with seed 42 on 91,425 chronological training rows and rank the next 40,697 validation rows. Those rows include 338 simulated positive outcomes. Both methods get 406 reviews. No new holdout scores were computed.

| Validation metric | Nine original features | Original plus six graph features |
| --- | ---: | ---: |
| Average precision | 0.873609 | 0.881958 |
| Fraud cases in top 406 | 284 | 287 |
| False positives | 122 | 119 |
| Missed cases | 54 | 51 |
| Precision at 406 | 69.95% | 70.69% |
| Recall at 406 | 84.02% | 84.91% |
| F1 at 406 | 0.7634 | 0.7715 |

The average precision difference was **+0.008349**. Across 500 paired resamples of the same 18 validation days, the 2.5th and 97.5th percentiles were **−0.000289 and +0.015965**. This exercise reuses the validation dates used for Phase 03 selection. It provides exploratory evidence only. Immediate receipt and label availability remain assumptions of the simulation.

The local temporal replay uses the same label-free payment edges as Neo4j. It computes graph counts before adding a simultaneous receipt group. The experiment excludes March 14 onward from feature generation and model evaluation. The full projection still contains the complete historical quarter. The Phase 03 bundle, decision cutoff and Phase 04 explanations were preserved.

## Reproduction record

- Input SHA-256 `1e01fcef37ec5ca31f874aadf9dc5399f6d2fb587a03972c216699bf14047f64`.
- Projection `3692895`, neighborhood queries `e127239`, graph comparison `3900890`, report renderer `f7725db`.
- CPython 3.10.11, Neo4j driver 5.28.2, Java 21 and the [Phase 03 lockfile](../../ml_engine/requirements.lock).
- Seventeen graph checks passed, including two against the running Neo4j instance. The 22 data and 20 ML and explainability tests also passed.
