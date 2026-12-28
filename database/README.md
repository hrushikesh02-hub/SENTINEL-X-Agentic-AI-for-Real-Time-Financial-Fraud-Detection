# Persistence contracts

**Planned.** PostgreSQL will own transaction records, decision history, cases and audit events. Neo4j will hold a rebuildable relationship projection keyed by stable source identifiers.

Keep future schema migrations and constraints here. Each change should explain compatibility with prior writers, backfill requirements and recovery. Local database volumes belong outside version control.
