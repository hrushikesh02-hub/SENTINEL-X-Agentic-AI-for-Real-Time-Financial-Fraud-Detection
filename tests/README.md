# Verification strategy

**Planned across implementation phases.** Keep unit tests close to their owners. Use this directory for shared contract checks, cross-module integration tests and end-to-end scenarios.

Start with synthetic fixtures for duplicates, out-of-order events and missing fields. Later cover stale graph projections, unauthorized case access, evidence attribution and reconnects. Never use live customer records or provider credentials in fixtures.
