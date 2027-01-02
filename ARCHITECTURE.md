# SENTINEL-X architecture

> **Planned online system · Phase 06 update.** The [data pipeline](data_engineering/README.md) prepares historical features using [receipt time](docs/architecture/0001-offline-snapshots.md). The [offline ML engine](ml_engine/README.md) evaluates classifiers and produces [TreeSHAP explanations](docs/research/phase-04-results.md). A [local Neo4j projection](graph_intelligence/README.md) supports historical card and merchant lookups. [Offline GraphRAG](graphrag/README.md) combines these lookups with attributed guidance. The diagrams describe future online behavior. There is no deployed production system.

## 1. System boundaries

A transaction caller needs a stable response even when an investigation takes minutes. Separate the request path from background enrichment. Persist the assessment and any request for review together so a worker can recover after a crash. A reviewer must be able to distinguish the information available at decision time from evidence obtained later.

```mermaid
flowchart TB
    S["Transaction source"] --> API["FastAPI ingress"]
    subgraph Decision["Transaction path"]
        API --> F["Feature snapshot"]
        F --> M["Model signals"]
        M --> R["Risk policy"]
    end
    R --> PG[("PostgreSQL")]
    PG -->|Committed events| O["Outbox relay"]
    subgraph Background["Background processing"]
        O --> P["Graph projector"]
        P --> G[("Neo4j")]
        O --> X["SHAP explanation"]
        O --> W["LangGraph worker"]
        G --> E["GraphRAG retriever"]
        D["Approved documents"] --> E
        E -->|Cited evidence| W
    end
    X -->|Attributions| PG
    W -->|Case revisions| PG
    PG --> C["FastAPI case endpoints"]
    C -->|HTTP snapshots and WebSocket events| UI["Analyst workspace"]
```

The outbox is a proposed PostgreSQL table of work recorded in the same transaction as a state change. A relay delivers committed events to consumers. Delivery can repeat. Each consumer must identify previously processed events. Event types select consumers so saving a draft cannot recursively reopen an investigation.

## 2. Transaction processing

```mermaid
flowchart TD
    A["Authenticate and authorize"] --> B{"Valid event?"}
    B -->|No| C["Reject with safe error"]
    B -->|Yes| D{"Tenant and event ID seen?"}
    D -->|Identical retry| E["Return stored outcome or pending state"]
    D -->|Different payload| F["Report conflict"]
    D -->|New| G["Reserve ID and capture feature snapshot"]
    G --> H["Supervised estimate"]
    G --> I["Anomaly signal"]
    H --> J["Check signal availability and versions"]
    I --> J
    J --> K{"Required inputs available?"}
    K -->|Yes| L["Apply versioned risk policy"]
    K -->|No| M["Record incomplete assessment"]
    L --> N["Commit outcome and any review event"]
    M --> N
    N --> O["Return recorded outcome"]
    N -->|Review needed| P["Schedule asynchronous investigation"]
```

### Event contract and feature engineering

1. **Ingress.** Validate the source, tenant scope, event ID, schema version, event time, currency, integer amount in minor units and pseudonymous entity references. Record receipt time separately. Reject malformed input before scoring.
2. **Idempotency.** Enforce a unique tenant and event ID pair in PostgreSQL. Compare canonical payloads on retries. Use a time-limited processing claim so interrupted work can resume. A stale worker must lose its right to finalize once its claim expires.
3. **Feature snapshot.** Capture the observation cutoff, feature version, values and missingness. For historical features, use only records that had occurred and were available by the cutoff. Exclude the current event from its own history. Apply identical definitions during training and serving.
4. **Late data.** Preserve the original snapshot. If late evidence warrants reassessment, append a linked revision with its own cutoff. Do not rewrite history or use a future fraud label as a feature.

### Hybrid detection and dynamic risk

| Signal | Intended interpretation | Validation before use |
| --- | --- | --- |
| XGBoost or LightGBM | Supervised estimate from labeled tabular history | Compare candidates on chronological splits, check calibration and label delay |
| Isolation Forest | Relative unusualness against a reference population | Document score direction, reference window, missingness and drift |
| Graph context | Previously observed relationships, when sufficiently fresh | Record projection watermark and test the value of each feature |
| SHAP | Contribution of a feature to a specific model output | Retain model, output scale, background reference and snapshot ID |

Select a supervised candidate against a baseline. Do not assume that combining both classifiers improves results. The risk policy will use validated transformations and thresholds to map distinct signals and current context to a review priority. Raw anomaly scores and probabilities have different scales. No weights, cutoffs or latency budgets have been established.

Version the policy independently of model artifacts. Record each signal, availability flag, policy version, resulting assessment and reason codes. Missing mandatory signals produce an incomplete assessment for review. Optional stale context is marked unavailable. An explanation can arrive later and describes model behavior without establishing causation.

### Example of a retry

A caller times out after the database commits a decision. Its retry carries the same event ID and payload. The API reads the stored outcome and returns its decision ID. The graph projector also recognizes the original event ID, so replay creates no second transfer. A changed amount under the same ID produces a conflict.

## 3. Persistence and graph intelligence

Phase 05 reads an immutable Sparkov CSV, verifies its digest, and writes card-to-merchant payments in checkpointed transactions. The projection holds an entire historical quarter. Time-bounded queries filter both edges of each shared-merchant path by receipt. An offline comparison reconstructs the same history incrementally for each decision. Neither projectors nor queries infer device links or account transfers from merchant payments. PostgreSQL ingestion and outbox delivery remain future work.

| Owner | Planned records | Consistency and recovery |
| --- | --- | --- |
| PostgreSQL | Transactions, processing claims, feature snapshots, decisions, case revisions, evidence references, audit trail and outbox | Authoritative writes, unique constraints, transactional updates and tested restores |
| Neo4j | Scoped accounts, devices, merchants and time-stamped transfer or usage relationships | Derived view with a per-source watermark, rebuildable from authorized records |
| MLflow and artifact storage | Run parameters, evaluation metadata, versioned models and explanation references | Pin the artifact and feature contract used by each decision |
| Approved evidence collection | Versioned documents, access metadata, passage identifiers and embeddings | Reindex when sources, permissions or embedding versions change |

PostgreSQL owns case state. A transfer can appear as an account-to-account edge keyed by its source event ID. Device usage and merchant relationships require their own observation times and provenance. Restrict traversal by tenant, time, relationship type, hop count and result count. A shared device is a lead with possible alternative explanations.

Track the last fully applied projection position. If the graph lags, display its watermark, omit stale features and allow a later evidence refresh. Deletion and retention changes must propagate to derived stores, caches and indexes. The embedding index and event transport remain open choices.

## 4. Evidence retrieval and multi-agent investigation

Phase 06 accepts one Sparkov payment and a question from a trusted local operator. A scoped read retrieves historical paths and merchant totals. The retriever filters allowed review notes, deduplicates by section and document revision, then combines local MiniLM similarity, term overlap and the graph context. A template cites one relevant graph observation and quotes the leading passage when available. The bundle records the source digest, observation window, retrieval time, publication date, limitations and watermark. Access is checked again at export.

The eight project notes are retrospective guidance. Their contents never enter the decision-time feature pipeline. Small-corpus search runs in memory. Multi-user identity, case authorization and persistent indexing remain future work. The following investigation workflow is planned.

```mermaid
flowchart TD
    A["Review event and case ID"] --> B["LangGraph loads case revision"]
    B --> T["Triage sets scope and budget"]
    T --> M["Model reviewer reads signals and SHAP"]
    T --> G["Graph reviewer inspects bounded paths"]
    T --> E["Evidence reviewer queries GraphRAG"]
    M --> J["Join findings and missing inputs"]
    G --> J
    E --> J
    J --> V{"Sources support the claims?"}
    V -->|Yes| D["Draft cited case summary"]
    V -->|No| R{"Retry budget remains?"}
    R -->|Yes| Q["Narrow the evidence request"]
    Q --> E
    R -->|No| U["Flag unresolved questions"]
    D --> H["Analyst review"]
    U --> H
    H --> P["Record disposition and audit history"]
```

LangGraph will coordinate a checkpointed workflow keyed by tenant, case and revision. Each specialist receives the minimum relevant context. The model reviewer explains the recorded output. The graph reviewer tests relationship hypotheses. The evidence reviewer collects attributable passages. A verification step checks citations and conflicting evidence before drafting.

Keep completed findings when retrying a single branch. Every branch must return findings or an explicit unavailable state within its time budget. Limit iterations, tool calls and provider spend. Persist transitions and tool references with a revision check to prevent duplicate or stale updates. Treat retrieved text as untrusted content. Agents cannot change a transaction, freeze funds or decide a case. An analyst records the disposition.

## 5. API, live updates and interface

FastAPI will expose versioned ingestion, decision lookup, case history, evidence and review contracts. Check role and object access on each read or mutation. Require the expected case revision for updates so concurrent edits surface a conflict.

The React and TypeScript client will fetch an authorized HTTP snapshot, then subscribe over WebSockets with a revision cursor. Send compact case IDs and revision numbers. Ignore repeats, refresh on gaps and refetch a snapshot after an expired cursor. Recheck authorization on reconnect and revoke subscriptions when access changes.

Cytoscape.js will visualize selected paths alongside a text alternative. Tailwind CSS will support consistent layout, and Framer Motion will respect reduced-motion preferences. Distinguish original scores, subsequent evidence and analyst decisions in the timeline.

## 6. Security and operational boundaries

- Authenticate callers and validate JWT issuer, audience, allowed algorithm and expiry. Derive tenant scope from trusted identity. Restrict service accounts to their required operations.
- Encrypt transport and stored sensitive data. Minimize collected fields, separate identifiers from derived features and exclude raw payloads, tokens and provider prompts from logs.
- Keep signing material and provider credentials in server-side secret storage. Send only authorized, minimized context to approved providers. Enforce tool permissions outside model prompts.
- Audit access, evidence revisions and dispositions. Define retention, redaction and restore procedures before accepting sensitive data. Test tenant isolation across stores and subscriptions.
- Rate-limit ingress, cap graph queries and bound pending work. Fail explicitly if a decision cannot be persisted. Never acknowledge an uncommitted outcome as complete.

## 7. Capacity and technology trade-offs

Start with modular Python components and separately schedulable background work. FastAPI provides typed request contracts, while CPU-heavy inference needs measured concurrency limits. Scale stateless request handlers separately from investigation workers. Partition work by tenant and entity where ordering matters. Use bounded retries, backoff and a review queue for exhausted work.

PostgreSQL transactions simplify idempotency and case history. Neo4j makes variable-length path queries practical to express but adds projection delay. LangGraph makes retries and human handoffs explicit at the cost of checkpoint management. MLflow connects experiments to artifacts. Docker will package reproducible environments once executable components exist.

Measure request latency by percentile, error rate, backlog age, duplicate handling, projection lag, explanation availability and citation coverage. Track model quality only where labels have matured. Choose capacity targets after representative load and failure tests.

## 8. Open decisions

Document the transaction schema, label horizon, policy ownership, acceptable graph lag, recovery objectives, model provider restrictions and workload targets before relying on them. Use the [decision record format](docs/architecture/decision-records.md) and [research plan](docs/research/evaluation-plan.md) to record evidence and trade-offs.
