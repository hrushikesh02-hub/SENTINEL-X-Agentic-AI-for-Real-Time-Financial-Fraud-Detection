# Phase 05 · Sparkov card and merchant graph

The graph supports two questions. Which cards paid a particular merchant before an event? Which other cards visited the same merchants as the selected card? The [verified results](../docs/research/phase-05-results.md) cover 173,330 simulated payments.

## Setup

Use the [Sparkov Q1 snapshot](../data_engineering/README.md) at `datasets/sparkov-2019q1/events.csv`. Use the [Phase 03 environment](../ml_engine/README.md) for the comparison and full tests. From the repository root install the [graph dependencies](requirements.txt).

```powershell
.\.venv\Scripts\python.exe -m pip install -r graph_intelligence/requirements.txt
```

Use a dedicated Neo4j database for this offline projection. The tested instance uses [Neo4j Community](https://neo4j.com/deployment-center/) 5.26.35 and Java 21. Keep authentication enabled. For a new installation follow the [Windows setup guide](https://neo4j.com/docs/operations-manual/current/installation/windows/). Set `NEO4J_URI`, `NEO4J_DATABASE`, `NEO4J_USERNAME` and `NEO4J_PASSWORD` in the process environment. The Python commands do not load a dotenv file. Use a database user with schema and write access for import and read access for inspection.

### Reopening the verified local Windows instance

This checkout already has an ignored instance under `database/volumes/`. It listens only on loopback Bolt port 17687, with HTTP and HTTPS disabled. No Windows service is installed. The verified ZIP SHA-256 is `7ccdce8ea5ff70e424afc33f9595180d4d6853c54dd1d38ff11e4479a114d867`. The local files and Windows-protected credential are absent from fresh clones.

In a PowerShell terminal at the repository root, use Java 21 to start the database in the foreground. Stop with Ctrl+C and wait for the shutdown log.

```powershell
$env:JAVA_HOME = Join-Path $env:USERPROFILE '.jdks\jbr-21.0.11'
$env:NEO4J_HOME = (Resolve-Path 'database/volumes/neo4j-community-5.26.35').Path
& "$env:NEO4J_HOME\bin\neo4j.bat" console
```

In another local PowerShell terminal under the same Windows account, set the session variables without printing the credential.

```powershell
$cred = Import-Clixml -LiteralPath 'database/volumes/neo4j-community-5.26.35/local.credential.xml'
$env:NEO4J_URI = 'bolt://127.0.0.1:17687'
$env:NEO4J_DATABASE = 'neo4j'
$env:NEO4J_USERNAME = $cred.UserName
$env:NEO4J_PASSWORD = $cred.GetNetworkCredential().Password
```

Close the session when finished. Never commit the volume, a credential export or detailed reports.

## Commands

```powershell
.\.venv\Scripts\python.exe -m graph_intelligence project --batch-size 2000
.\.venv\Scripts\python.exe -m graph_intelligence status
.\.venv\Scripts\python.exe -m graph_intelligence context --event-id be59daf8e9e41a4d57fc1e6c59b63828 --hours 168 --limit 3 --report datasets/sparkov-2019q1/my-graph.html
```

The event ID belongs to the first flagged validation payment in Phase 04. Choose a fresh HTML path or omit `--report` for JSON only. Context defaults to 24 hours and 10 results. The maximum window is 168 hours and each list is capped at 50 entries. The requested window starts inclusively and ends strictly before receipt, excluding the anchor and any ties. Queries use the Sparkov tenant, the anchor currency and a 15-second timeout per query.

Each peer is a different card connected through one or more distinct shared merchants. Sort peers by number of shared merchants with a stable alias tie-break. Each peer includes up to three example merchant paths, each backed by the earliest corresponding payment ID and timestamp on both sides. The HTML shows the top peer. Shared shopping patterns do not establish common ownership or fraud. The report can contain sensitive references and stays local.

## Storage and replay

- Each `(:SXCard)-[:SX_PAID]->(:SXMerchant)` edge carries tenant, event ID, event and receipt times (UTC epoch seconds), integer minor units and currency. Nodes use tenant and alias. Unique constraints preserve distinct payments between the same two nodes. No fraud labels, SHAP values, names or raw card numbers are projected.
- A single `SXProjection` checkpoint per tenant records the source digest, applied offset, last receipt, last event and completion state. Batch writes and checkpoint movement share a transaction. Use one writer. Rerun `project` after interruption. Conflicts or a mismatched source fail explicitly.
- The fixed input is validated and sorted before writing. Completion requires a full comparison of the stored links with the input. A completed replay rechecks all edges without adding duplicates. `status` and `context` require the completed snapshot. The watermark records the last receipt in this historical dataset and is not a live replication guarantee.
- Treat the projection as immutable after verification. For replacement or recovery, rebuild from the approved source into a fresh isolated database. Changing the pinned source requires an explicit data contract revision. No command deletes data.

## Historical features and tests

```powershell
.\.venv\Scripts\python.exe -m graph_intelligence.compare
$env:SENTINEL_GRAPH_INTEGRATION = '1'
.\.venv\Scripts\python.exe -m unittest discover -s graph_intelligence -t . -v
```

The comparison computes six edge-history features locally from the same input. Per merchant it counts payments and distinct cards for one and 24 hours, sums 24-hour volume and counts previous daily payments by the selected card. It maintains separate histories by currency and tenant. It groups equal receipt times before advancing history. Neither graph labels nor the evaluation holdout enter the features.

The comparison needs no database. Without the integration flag the suite skips the two live Neo4j tests. Enable them after projection to compare the watermark, merchant statistics, peers and example paths with direct source calculations.
