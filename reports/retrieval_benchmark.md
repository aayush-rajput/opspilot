# Retrieval benchmark

Embedder: spacy:en_core_web_md. Reranker: lexical-coverage (a heuristic, not a cross-encoder). Queries: 35 with answers, 8 without. Metrics at K=3, computed on source sections or incidents, not chunks.

The gold set was written by the project author who also wrote the corpus, so
scores are optimistic and the set is small. Differences of a few points are noise.

| Configuration | Chunks | Recall@3 | Precision@3 | MRR | Wrongly abstained | Correctly abstained | p50 ms | p95 ms |
|---|---|---|---|---|---|---|---|---|
| BM25 only | 70 | 0.867 | 0.59 | 0.937 | 4/35 | 8/8 | 0.4 | 0.6 |
| Vector only | 70 | 0.624 | 0.429 | 0.742 | 11/35 | 8/8 | 1.8 | 2.3 |
| Hybrid (RRF) | 70 | 0.819 | 0.562 | 0.903 | 4/35 | 8/8 | 1.9 | 2.4 |
| Hybrid + reranker | 70 | 0.867 | 0.59 | 0.922 | 4/35 | 8/8 | 2.5 | 3.0 |
| Hybrid + reranker, chunks 300/50 | 101 | 0.867 | 0.59 | 0.925 | 4/35 | 8/8 | 2.6 | 3.0 |
| Hybrid + reranker, chunks 200/40 | 128 | 0.867 | 0.59 | 0.939 | 4/35 | 8/8 | 2.8 | 3.2 |

## Recall@3 by query type

| Configuration | lexical | paraphrase |
|---|---|---|
| BM25 only | 1.0 | 0.754 |
| Vector only | 0.781 | 0.491 |
| Hybrid (RRF) | 0.906 | 0.746 |
| Hybrid + reranker | 1.0 | 0.754 |
| Hybrid + reranker, chunks 300/50 | 1.0 | 0.754 |
| Hybrid + reranker, chunks 200/40 | 1.0 | 0.754 |

## Failure cases

Queries with no relevant source in the top 3 for **Hybrid + reranker, chunks 200/40**:

- "secure connection keeps cutting out every eight hours" expected ['INC-0003', 'network_vpn#vpn-tunnel-drops-every-few-minutes'], got ['database_operations#query-timeouts', 'INC-0029', 'database_operations#connection-pool-exhausted']
- "email program shuts down when I open a file attached to a message" expected ['INC-0022', 'software_apps#outlook-crashes-opening-attachments'], got ['INC-0013', 'hardware_devices#laptop-battery-drains-fast', 'hardware_devices#printer-paper-jam']

Environment: Python 3.13.18, 2 CPUs, x86_64. Latency is for this machine only.
