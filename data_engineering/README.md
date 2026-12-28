# Data engineering

**Phase 02.** Use synthetic or authorized pseudonymous data only. Record source permissions and retention limits before acquiring any data. Store local input and generated files under the ignored `datasets/` directory.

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
