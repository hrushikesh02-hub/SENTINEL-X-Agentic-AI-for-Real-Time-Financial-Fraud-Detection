# Phase 06 · GraphRAG for a historical payment

Ask a short question about one Sparkov payment. The tool returns a JSON evidence bundle and can write a local HTML report with linked citations. It runs on the [verified Neo4j projection](../graph_intelligence/README.md) and eight [project review notes](guidance.md). See the [results and limitations](../docs/research/phase-06-results.md).

## Prepare a local checkout

Use the project's Python 3.10 virtual environment on Windows x64. Start the Phase 05 database and set the four Neo4j process variables as described in the graph guide. The queries only need read access. The live tests additionally use the pinned Sparkov CSV.

From the repository root, install [Phase 06 dependencies](requirements.txt) and download the pinned [MiniLM model](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) once. Skip the downloads if the verified files are already present. Use an AVX2-compatible CPU for this build.

```powershell
$python = '.\.venv\Scripts\python.exe'
& $python -m pip install -c ml_engine/requirements.lock -r graphrag/requirements.txt
$base = 'https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/resolve/1110a243fdf4706b3f48f1d95db1a4f5529b4d41'
$folder = 'datasets/graphrag-model'
New-Item -ItemType Directory -Path $folder -Force | Out-Null
Invoke-WebRequest "$base/tokenizer.json" -OutFile "$folder/tokenizer.json"
Invoke-WebRequest "$base/onnx/model_quint8_avx2.onnx" -OutFile "$folder/model_quint8_avx2.onnx"
& $python -m graphrag.benchmark
```

[Search](search.py) checks both SHA-256 digests before opening either file for inference. The benchmark needs no database. Questions and records stay local during retrieval. No LLM key, hosted vector store or network model lookup is required.

## Review a payment

```powershell
& $python -m graphrag --event-id be59daf8e9e41a4d57fc1e6c59b63828 --hours 168 --question "How many merchants did the closest other card share, and does this prove coordination?" --report datasets/my-evidence.html
```

Choose a new report path under the ignored `datasets/` directory. Omit `--report` for JSON alone. Add `--graph-only` to omit text retrieval and skip loading the model. Close the credential-bearing session and stop the local database after use. The output includes the question, aliases and payment references. Keep it private.

Other example questions include “How many distinct cards paid this merchant?” and “When was this card's latest purchase?” The window defaults to 24 hours and accepts 1–168. Keep questions to 500 characters or fewer and within 256 model tokens including special tokens.

## How to read the result

1. The trusted local operator can select any Sparkov anchor. The Python caller supplies a [scope](evidence.py) granting that anchor, its bounded neighborhood and a subset of project notes. The tool checks access before querying, filters sections before embedding and checks the returned scope before export. There is no user login, role directory or remote endpoint. Never expose this CLI as an authorization service.
2. The Phase 05 queries require the complete pinned snapshot. Each historical payment must fall in the interval from the start inclusive to the anchor receipt exclusive. Each list contains up to three rows, with up to three example paths per peer. Merchant totals and distinct counts are computed before display limits. The JSON preserves both sides of each example, including payment IDs and receipt times.
3. The retriever deduplicates passages by section and normalized document SHA-256. It embeds the question and permitted notes together, mean-pools unpadded tokens and normalizes each vector. It combines 80% cosine similarity with 20% unique query term coverage. Scores below 0.26 are discarded before a 0.04 bonus for topics supported by the observed graph. Source ID breaks ties. These are heuristic ranking weights. Scores are not probabilities.
4. Up to two passages are returned. A template selects one observation about merchants, recent activity, overlap or timing using the leading topic or question keywords. The first matching note is quoted separately. The JSON `cite` keys resolve through `references` into `graph` or to a `guidance` item by ID. An empty `answer` means insufficient support. Broad or multi-part questions can receive partial or irrelevant answers. Check the cited evidence.
5. `history` can be empty even for a valid payment. Guidance can be matched, disabled or absent. A missing anchor, incomplete projection, incompatible digest or receipt beyond the watermark stops retrieval. The watermark describes a historical snapshot. Notes are retrospective and cannot be used as contemporaneous features.

## Tests

```powershell
& $python -m unittest discover -s graphrag -t . -v
$env:SENTINEL_GRAPHRAG_INTEGRATION = '1'
& $python -m unittest discover -s graphrag -t . -v
```

The first command skips the two live tests in a fresh session. The second compares cited paths with the local CSV, checks the earliest payment and compares graph-only and augmented output. No test writes graph data.
