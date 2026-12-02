# Decision log

| Decision | Why | Cost / caveat |
|---|---|---|
| Priority is a written rule policy, not a model | First model scored F1 0.16 on unseen wording; rules are auditable | Rules need maintenance |
| Mask before model, log or database | Privacy by construction | spaCy misses some names |
| Abstain when evidence is weak | A confident wrong fix is worse than "need more details" | Some valid tickets get questions |
| Tools are read-only; `escalate` only records | Human approval always | Less automation |
| LLM optional, output validated (schema, citations, overlap) | Works offline; limits hallucination | Overlap is a weak check |
| Default embedder is spaCy vectors | HuggingFace unavailable at build time | Weakest retrieval mode; swap via env |
| Default mode hybrid_rerank | Expected to help paraphrases with a better embedder | Benchmark shows BM25 ties it today |
| SQLite default, PostgreSQL via DATABASE_URL | Zero setup locally | Postgres untested here |
| Ingestion needs admin key and is off by default | Prevents anonymous knowledge poisoning | Single shared key |
