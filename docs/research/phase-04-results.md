# Phase 04 · Explaining Sparkov review flags

The frozen XGBoost classifier assigned **406 of 40,697 validation payments** to review. Across all payments, the current amount had the largest average contribution by magnitude. Among review candidates, the largest contribution came from spending in the preceding 24 hours.

This analysis explains the [Phase 03 supervised model](phase-03-results.md). It uses the February 24–March 13, 2019 validation features only. No labels were needed. No estimator was retrained, no cutoff changed and the March 14–31 holdout was left alone.

## Reading one explanation

The first flagged payment in receipt order scored **0.298025** against a cutoff of **0.191099**. Its amount ($323.65) and payment hour (01:00–01:59 UTC) raised the score. Earlier spending of $139.52 over 24 hours lowered it. Those three terms contributed +4.5632, +1.7020 and −1.4687 respectively in log odds.

The model starts from a reference of −5.524668 log odds. Adding all nine signed contributions gives −0.85672 for this payment. Applying the logistic function gives the displayed score. The number describes a model output. It does not establish a real-world probability of fraud, intent or an actual financial loss.

## Aggregate feature contributions

Each number below is the average absolute SHAP contribution in log odds for the indicated group. Magnitudes measure how much a feature moved the model output in either direction. The groups are defined by the frozen review cutoff. They do not represent confirmed outcomes.

| Feature | All 40,697 | Flagged 406 | Below cutoff 40,291 |
| --- | ---: | ---: | ---: |
| Payment amount | 1.7107 | 3.0244 | 1.6975 |
| Prior 24-hour spending | 1.0190 | 3.6884 | 0.9921 |
| Payment hour, UTC | 0.7051 | 1.0684 | 0.7014 |
| Weekday, UTC | 0.2443 | 0.2189 | 0.2445 |
| Prior one-hour spending | 0.1656 | 0.7165 | 0.1601 |
| Distinct merchants in prior 24 hours | 0.1256 | 0.2317 | 0.1246 |
| Prior 24-hour payment count | 0.0950 | 0.1715 | 0.0942 |
| Prior one-hour payment count | 0.0356 | 0.1297 | 0.0346 |
| Merchant seen in prior 24 hours | 0.0000 | 0.0000 | 0.0000 |

The zero contribution applies to this model and snapshot only. Overlapping time windows and related inputs can share attribution. Neither the ranking nor an individual contribution predicts the causal effect of changing a transaction.

## Method and verification

The [XGBoost prediction API](https://xgboost.readthedocs.io/en/release_2.1.0/python/python_api.html#xgboost.Booster.predict) provides TreeSHAP via `pred_contribs=True`. Approximation is disabled. The final output column is the bias term, with the training path cover in the fitted trees as the reference. The baseline is independent of the other transactions in the explanation batch. The supervised score determines the flag, including equality at the frozen cutoff. Display rounding never changes the decision.

| Independent check | Observed result |
| --- | ---: |
| Saved score and review flag matches | 40,697 / 40,697 |
| Maximum difference from saved Phase 03 score | 0 |
| Maximum log-odds reconstruction error | 0.000007366 |
| Maximum reconstructed score error | 0.000001151 |
| Same first flagged event in single and batch modes | Identical |

The last two errors are rounded up. The exporter rejects a batch above 0.00005 log odds or 0.00001 score error. Independent verification checked event keys, receipt timestamps, feature values, all three group rankings and the six-decimal example against full-precision outputs. See the [reproduction guide](../../ml_engine/README.md) for the CLI.

## Run identity

- Model run `sparkov-q1-seed42` at training revision `fcf791b` with XGBoost 2.1.4.
- Model bundle SHA-256 `d90205f591c79e36f115fe67807dccc9bfc7490a7e31579ba56910d311545e87`.
- Validation features SHA-256 `fadc3e74eb7237ad98e5f8a33c1ac8f0cfc5a9530418670a527929a4b0aad9bc`.
- Local transaction explanation SHA-256 `6b2001d760168eb8e135f6a3a01ba2a8009b00674ff8d3c8924c68912c4b4bfb`.

The detailed report and transaction exports stay outside Git. Isolation Forest and the exploratory combined ranking are outside the scope of these explanations.
