# Phase 06 · Evidence retrieval on Sparkov

**On the example payment, GraphRAG returned the same historical evidence as the graph-only query and added a cited explanation of what a shared merchant can establish.** This is an offline verification of retrieval and attribution. No fraud score, threshold or holdout evaluation changed.

## One payment, two evidence sets

The question concerned the [Phase 05 example](phase-05-results.md) and its preceding seven days. How many merchants did the closest other card share, and does this prove coordination?

| Evidence | Graph only | Graph with guidance |
| --- | --- | --- |
| Highest shared-merchant count | 4 | 4 |
| Example paths shown for this pair | 3 | 3 |
| Passage quoted in the answer | None | [Overlap](../../graphrag/guidance.md#overlap) |
| Interpretation | A fixed caution accompanies the count | The note also explains how unrelated shoppers can visit the same popular stores |

The graph payloads matched exactly. For each of the three returned peers the live test recomputed distinct shared merchants from the CSV and checked both payment IDs, corresponding cards, merchant and window membership for every example. The report's graph and text links each resolved to one section. The quote matched its source passage. A separate query for the earliest payment returned empty history. The example paths illustrate a count computed over all matching merchants. Reproducing the entire count requires the source or graph query.

## Small text retrieval check

The [fixed question set](../../graphrag/benchmark.py) was committed in `b774b6e`. It evaluates the text ranker without graph bonuses using one question per note and two unrelated questions. Run it with the [setup guide](../../graphrag/README.md).

| Check | Observed |
| --- | ---: |
| Intended topic ranked first | 8 of 8 |
| Unrelated questions with no returned note | 2 of 2 |

These questions were written for this corpus. There was no independent reviewer or representative test population. The check does not estimate production accuracy, unsupported claim rates, analyst time saved or detection improvements. Keywords may select a related graph fact even when the question asks for something the graph cannot answer. A reviewer must distinguish historical evidence from retrospective guidance. No automated verdict is issued.

## Reproduction record

- Recorded 2027-01-02 with CPython 3.10.11, Neo4j Community 5.26.35, ONNX Runtime 1.22.1 and tokenizers 0.21.4. The [pinned encoder](../../graphrag/search.py) runs on CPU. The eight [review notes](../../graphrag/guidance.md) have normalized SHA-256 `ff73a7e9f6e5d8cd55cd337140867442009378d4b4da347218d402f8104bbce0`.
- Graph retrieval and citations at `1f5d9c7`, local report and CLI at `fd317a6`. The projection is the same 173,330-payment snapshot used in Phase 05.
- All 19 GraphRAG, 17 graph, 22 data and 20 ML and explanation tests passed, including four live checks across the two graph suites. The existing MLflow deprecation warnings remain.
