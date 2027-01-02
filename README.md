# SENTINEL-X

**Agentic AI for Real-Time Financial Fraud Detection**

SENTINEL-X is a research and engineering project exploring how to score a transaction promptly and give an investigator a reproducible account of why it was flagged.

> **Phase 06 · GraphRAG complete.** The offline pipeline prepares Sparkov payments, trains classifiers, explains XGBoost scores and queries Neo4j. [Review one payment](graphrag/README.md) with cited graph paths and local guidance. Explore the [model](docs/research/phase-03-results.md), [explanation](docs/research/phase-04-results.md), [graph](docs/research/phase-05-results.md) and [retrieval](docs/research/phase-06-results.md) results. Agent investigations, online services and the analyst interface remain planned.

[Architecture](ARCHITECTURE.md) · [Development guide](DEVELOPMENT.md) · [Phase tracker](PROJECT_PROGRESS.md) · [Evaluation plan](docs/research/evaluation-plan.md)

## Problem and motivation

A transfer to a new recipient can look unusual for a returning customer. The same transfer might be routine for someone opening an account. A score alone leaves a reviewer with several questions. Which history was available at that instant? Was the device shared? Did a later observation change the interpretation?

The project will separate the time-sensitive decision from the slower work of collecting and checking evidence. This allows an analyst to revisit an alert without silently changing the original decision.

## Research and engineering objectives

- Measure how supervised and anomaly signals affect alert quality at a fixed review capacity.
- Reconstruct a decision from its input window, feature definitions, model versions and policy version.
- Test whether graph relationships improve detection when only past observations are visible.
- Make every factual claim in a case summary traceable to an authorized source.
- Evaluate transaction latency and investigation quality separately, including failure cases.

## Proposed system

The scoring path will validate events, compute point-in-time features and persist the result. A separate investigation path will assemble explanations and evidence for cases selected for review.

```mermaid
flowchart TB
    I["Transaction source"] --> A["FastAPI ingestion"]
    A --> F["Point-in-time features"]
    F --> M["Supervised and anomaly signals"]
    M --> R["Versioned risk policy"]
    R --> P[("PostgreSQL decisions and cases")]
    P -->|Event projection| G[("Neo4j relationships")]
    P -->|Review requested| L["LangGraph investigation"]
    G --> E["GraphRAG evidence"]
    E --> L
    L -->|Cited draft| P
    P --> B["FastAPI case API"]
    B -->|HTTP and WebSockets| U["React analyst workspace"]
```

### Planned capabilities

| Stage | Intended output |
| --- | --- |
| Ingestion | Validated, deduplicated transaction with event and receipt times |
| Detection | Separate supervised and anomaly signals with a versioned risk assessment |
| Explanation | Feature contributions tied to a specific prediction |
| Graph analysis | Time-bounded paths between accounts, devices and counterparties |
| Investigation | Source-linked evidence, conflicts, missing information and a reviewable draft |
| Analyst review | Case history, relationship view, live updates and recorded disposition |

## Technology choices

| Area | Planned tools |
| --- | --- |
| API and events | Python, FastAPI, WebSockets |
| Modeling and explanation | XGBoost, LightGBM, Isolation Forest, SHAP |
| Experiment tracking | MLflow |
| Storage and retrieval | PostgreSQL, Neo4j, GraphRAG |
| Investigation | LangGraph with provider interfaces for language models and embeddings |
| Analyst interface | React, TypeScript, Tailwind CSS, Framer Motion, Cytoscape.js |
| Packaging | Docker |

## Development roadmap

| Phases | Milestones |
| --- | --- |
| 01 | Repository, architecture and development workflow |
| 02–04 | Data engineering, model evaluation and explainability |
| 05–07 | Graph intelligence, GraphRAG and multi-agent investigation |
| 08–09 | Backend integration and real-time processing |
| 10–11 | Frontend and investigation center |
| 12 | System testing and deployment |

Each phase requires an explicit transition. See the [tracker](PROJECT_PROGRESS.md) for current status.

## Getting started

Use Git and Python 3.10 or newer for standard-library data preparation. The ML experiment uses a separate Python 3.10 environment with [pinned dependencies](ml_engine/requirements.lock). From a parent directory, clone the development branch into a new folder.

```sh
git clone --branch development https://github.com/hrushikesh02-hub/SENTINEL-X-Agentic-AI-for-Real-Time-Financial-Fraud-Detection.git Sentinel-X
cd Sentinel-X
git status --short --branch
```

For an existing checkout, follow the [development guide](DEVELOPMENT.md).

### Run the offline data pipeline

The primary research dataset is the [Sparkov 2019 Q1 subset](data_engineering/README.md) with **173,330 simulated transactions** and 1,517 source-labeled fraud cases. The data guide describes how to reproduce it locally. For a smaller, download-free pipeline check, run the following commands.

```sh
python -m data_engineering demo --output datasets/example --seed 42
python -m unittest discover -s tests
```

Choose a new directory for each run. Open `datasets/example/prepared/manifest.json` for split sizes, checksums and quality counts. The example uses random labels for verification only. The [data guide](data_engineering/README.md) documents the authorized CSV workflow, feature definitions and label availability rules.

### Planned execution order

Once the corresponding phases ship, install the locked Python and npm dependencies, supply local settings, start the data stores, apply migrations, then start the API and workers. Launch the analyst interface last and verify it against synthetic test events. Commands and health checks will accompany each runnable component.

## Repository guide

| Directory | Responsibility |
| --- | --- |
| [data_engineering/](data_engineering/README.md) | Transaction contracts and feature definitions |
| [ml_engine/](ml_engine/README.md) | Experiments, inference and explanations |
| [graph_intelligence/](graph_intelligence/README.md) | Relationship projection and graph queries |
| [graphrag/](graphrag/README.md) | Evidence selection and attribution |
| [agentic_engine/](agentic_engine/README.md) | Investigation state and review handoffs |
| [database/](database/README.md) | Persistence contracts and migration ownership |
| [backend/](backend/README.md) | External API and integration |
| [frontend/](frontend/README.md) | Analyst experience |
| [tests/](tests/README.md) | Cross-module verification |
| [infrastructure/](infrastructure/README.md) | Deployment and recovery |
| docs/ | [Decisions](docs/architecture/decision-records.md), [reviews](docs/development/review-checklist.md) and [research](docs/research/evaluation-plan.md) |

## Future scope

After establishing a baseline, investigate signal drift, changes in analyst workload, and how evidence quality varies with delayed graph updates. Any production use would require separate validation and governance.

## Disclaimer

This is a proposed research system. It has not been evaluated for financial decisions. A risk estimate, graph connection or generated explanation is insufficient to establish fraud. Keep customer records, credentials and payment details out of the repository.
