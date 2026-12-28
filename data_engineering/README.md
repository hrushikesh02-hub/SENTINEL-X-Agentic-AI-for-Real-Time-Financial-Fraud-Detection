# Data engineering

**Phase 02.** Use synthetic or authorized pseudonymous data only. Record source permissions and retention limits before acquiring any data. Store local input and generated files under the ignored `datasets/` directory.

## Primary dataset · Sparkov 2019 Q1

The working dataset contains **173,330 unique simulated transactions** from the [Credit Card Transactions Fraud Detection Dataset](https://www.kaggle.com/datasets/kartik2112/fraud-detection) by kartik2112, version 1. Kaggle lists the dataset as CC0. The author generated it with Brandon Harris's [Sparkov simulator](https://github.com/namebrandon/Sparkov_Data_Generation). Keep the archive and derived data locally for this research project and remove them when no longer needed.

Download the version 1 ZIP into `datasets/sparkov-v1.zip`. From the project root, use a new output directory for each run.

```sh
python -m data_engineering sparkov --archive datasets/sparkov-v1.zip --output datasets/sparkov-2019q1
```

The verified archive SHA-256 is `4e32829b9ba5a6b17af707c513c15204011044df0e8971e431cedca3d8c0a8a1`. Check `source.json` for the archive, adapter and normalized file digests. The output includes `events.csv` and the same `prepared/` files as the generic workflow.

All transactions from January through March 2019 in `fraudTrain.csv` are retained. No rows were duplicated, removed or rebalanced within that interval. Source labels identify 1,517 simulated fraud cases and 171,813 legitimate transactions. The local holdout is separate from the publisher's untouched `fraudTest.csv`.

| Local split | Receipt dates inclusive | Records |
| --- | --- | ---: |
| Train | Jan 1 – Feb 23 | 91,425 |
| Validation | Feb 24 – Mar 13 | 40,697 |
| Test | Mar 14 – Mar 31 | 41,208 |

These windows divide 90 days into 54, 18 and 18 days. The number of transactions per day varies. The adapter keeps `trans_num` and `is_fraud`, maps card and merchant references to stable aliases, converts amounts to integer cents and excludes personal fields. Device IDs are unavailable. It treats the simulation clock as UTC, amounts as USD and receipt and label availability as immediate. These are benchmark assumptions. Device and delay features are constant in this dataset. Production label delays and real-world performance cannot be inferred from it.

## Smaller synthetic smoke test

```sh
python -m data_engineering demo --output datasets/example --seed 42
python -m unittest discover -s tests
```

Run from the repository root. Use a new output path for each run. No downloads or credentials are needed. The demo creates `events.csv` and passes it through the same preparation path as external data. Inspect `prepared/manifest.json` and the six exported CSVs.

The generator simulates 30 days of receipts starting 2026-01-01 UTC, two tenants, INR and USD amounts, missing devices, out-of-order events and 90 retries. Each split covers 18, 6 and 6 days respectively. The seed is an unsigned 32-bit integer. Default seed 42 produced the following counts in the local verification run.

| Split | Unique events | Available labels | Unavailable labels |
| --- | ---: | ---: | ---: |
| Train | 5,400 | 4,448 | 952 |
| Validation | 1,800 | 1,199 | 601 |
| Test | 1,800 | 1,193 | 607 |

Labels are random, with missing outcomes and simulated reporting delays of 1–72 hours. This fixture exercises data handling only. It cannot support claims about fraud patterns, model utility or real-world prevalence. It contains no customer data and can be discarded after testing.

## Prepare a source snapshot

From the repository root, use Python 3.10+ with the standard library. Review the source, document the label definition and confirm use and deletion requirements before ingesting an external snapshot. Replace the example identifiers with references to those records. The CLI records these identifiers without checking an external permissions registry or enforcing deletion.

```sh
python -m data_engineering prepare --input datasets/raw/events.csv --output datasets/prepared/run-001 --source-id example-v1 --permission-ref approval-001 --retention-ref policy-001 --validation-start 2026-01-15T00:00:00Z --test-start 2026-01-22T00:00:00Z --as-of 2026-02-01T00:00:00Z
```

Choose a fresh run directory, and select cutoffs that give each split at least one receipt. The command exits with an error on invalid data or an existing destination. This is an in-memory batch reader. Allow space for the input bytes, normalized records and sorted history. Run a single writer per destination. Use a separate run for each new source snapshot or cutoff change.

### Output and verification

- Each of `train`, `validation` and `test` has a `*_features.csv` and `*_labels.csv`. Join on both `tenant_id` and `event_id`. Only use the manifest's `feature_columns` as predictors. The join keys and receipt timestamp are metadata.
- Blank labels include both unconfirmed and embargoed outcomes. Exclude blanks from supervised evaluation. Preserve them in historical activity. An entire split may have no mature labels.
- `manifest.json` records source references, schema and feature versions, code and data SHA-256 digests, cutoffs, row counts, duplicate and exclusion counts, receipt ranges, missing devices and per-currency ranges. Only training includes class counts. No rebalancing, imputation or scaling is applied.
- Verify input rows equal the sum of exported rows, collapsed duplicates and excluded events. Recompute each file digest before reuse. Protect the output as carefully as the input and apply the same retention policy. Avoid opening untrusted CSVs in spreadsheets.

## CSV contract v1

Supply UTF-8 CSV with a header. All column names below must appear exactly once, in any order. Blank device and label fields are allowed. Other blanks, malformed rows and unknown columns invalidate the batch.

| Column | Requirement |
| --- | --- |
| `schema_version` | Literal `1` |
| `tenant_id`, `event_id` | Together identify one event within a snapshot |
| `account_id`, `counterparty_id` | Pseudonymous originating account and destination |
| `device_id` | Pseudonymous device or blank when unavailable |
| `event_time`, `received_at` | Occurrence and first receipt. Receipt cannot precede occurrence. |
| `amount_minor` | Positive integer, 1–18 digits with no leading zeros, in the source currency's minor units |
| `currency` | Three uppercase ASCII letters. The source owner must verify codes and units. |
| `label`, `label_available_at` | Both blank for unknown outcomes. Otherwise 0 or 1 and the time the outcome became known, at or after receipt. |

Use `0` for confirmed non-fraud and `1` for confirmed fraud. Unknown outcomes remain unknown. All times require whole seconds with an explicit offset, for example `2026-01-01T05:30:00+05:30`. The reader normalizes timestamps to UTC. IDs are case-sensitive ASCII letters, digits, underscores or hyphens, starting with a letter or digit, up to 64 characters. The format check cannot verify pseudonymization.

The reader collapses identical normalized observations and rejects conflicting copies, including inconsistent labels or receipt times. Supply one snapshot per run. Resolve corrections at the source.

## Feature contract v1

Use the first receipt as the offline decision time. Sort by receipt, tenant and event ID. At receipt `t`, aggregate only receipts in `[t - window, t)` for the same tenant, originating account and currency. Events received together cannot see each other. A late event contributes only after it arrives. No exchange rates or cross-currency totals are inferred.

| Input columns for future analysis | Definition |
| --- | --- |
| `amount_minor`, `currency` | Current value and currency code |
| `event_hour_utc`, `event_weekday_utc` | Occurrence hour 0–23 and weekday 0–6, Monday first |
| `receipt_delay_seconds` | Elapsed whole seconds from occurrence to receipt |
| `device_missing` | 1 if device is unknown, otherwise 0 |
| `count_1h`, `sum_minor_1h`, `count_24h`, `sum_minor_24h` | Prior counts and integer amounts over each window |
| `distinct_counterparties_24h` | Unique prior destinations in the last day |
| `counterparty_seen_24h`, `device_seen_24h` | Prior presence indicators. Unknown devices never match. |

## Split and label policy

Choose three increasing UTC instants before inspecting outcomes. Training ends at validation start, validation ends at test start, and test ends at the as-of instant. Each end is exclusive. Receipts at or after as-of are excluded. Earlier activity remains visible across boundaries, even for unlabeled events.

Expose a label only if its availability time is strictly earlier than its split end. Otherwise leave the target blank. This prevents hindsight leakage across splits. It does not correct selection bias from delayed outcomes. Check label coverage and define a maturity horizon before model evaluation. The start of the input has limited history, so allow a warm-up period when interpreting early features.
