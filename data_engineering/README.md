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
