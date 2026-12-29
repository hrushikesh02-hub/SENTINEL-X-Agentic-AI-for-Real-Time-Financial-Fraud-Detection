# Persistence contracts

**Phase 05.** Neo4j holds the rebuildable [Sparkov payment projection](../graph_intelligence/README.md) keyed by tenant and event ID. Local database files live under the ignored `database/volumes/` directory. PostgreSQL ownership of transaction records, decision history, cases and audit events remains planned.

Keep future schema migrations and constraints here. Each change should explain compatibility with prior writers, backfill requirements and recovery. Local database volumes belong outside version control.
