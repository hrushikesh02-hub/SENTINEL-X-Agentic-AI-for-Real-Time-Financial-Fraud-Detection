# 0001 · Receipt-time snapshots

**Accepted for Phase 02 · 2026-12-28 · Data engineering**

## Context

An input row records when an event happened, when the system first observed it and when a label became available. Late arrivals make these clocks differ. Sorting by occurrence alone can expose a payment that the system had yet to receive. Using file order makes a replay sensitive to CSV exports.

## Decision

Use first receipt for chronological partitions and historical windows. Normalize to UTC, reject receipts before occurrence and process simultaneous receipts as a group. Aggregate within tenant, account and currency. Preserve earlier history across partitions. Hide labels unavailable before their own partition ends.

Publish features and outcomes in separate files keyed by tenant and event. Record a versioned allowlist of feature columns. The [contract](../../data_engineering/README.md) defines the exact boundaries.

## Consequences

Receipt-time windows measure observable traffic. Delayed events still affect later windows. Source owners must supply reliable first receipts and label availability. A receipt timestamp is an offline proxy for a future decision cutoff, so compare serving behavior before reusing these features online.

This first implementation sorts an in-memory batch. A future disk-backed implementation must reproduce the same split keys and feature values. Use the direct-history comparison and replay tests as acceptance checks. Keep each source snapshot immutable within its retention window and regenerate into a new directory when definitions change.
