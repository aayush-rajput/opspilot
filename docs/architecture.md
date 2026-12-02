# Architecture

```
ticket -> masking (regex + Presidio/spaCy) -> triage
   triage = category model (TF-IDF + LR, confidence threshold) + priority policy (rules) + routing + features
   -> LangGraph agent
        plan: runbook search, past-incident search, service status, failure signals
        gather: bounded (max 8 tool calls, 30 s, one retry for temporary errors)
        validate: strong evidence? conflicting runbook versions? missing details?
          sufficient   -> recommend (LLM draft if configured and it passes checks, else extractive) -> safety
          weak, 1st try-> broaden search to all categories, gather again
          conflict / time out -> escalate (record only)
          weak, 2nd try -> ask for details, or escalate if critical
        safety: risk level from step wording, priority and impact; recommends escalation, never performs it
   -> SQLAlchemy store (masked text only) -> response (needs_human_approval = true)
```

Retrieval: BM25 + vectors (Qdrant) fused by reciprocal rank (k=60), lexical rerank, then an evidence-sufficiency
gate (coverage >= 0.3 and >= 2 matched terms) so unrelated tickets get "no evidence" rather than a guess.
Deprecated and unreviewed documents are excluded from search.

Storage tables: tickets, predictions, investigations, evidence, recommendations, feedback, model_registry, audit_log.

Monitoring: PSI on category mix and confidence vs training reference; accuracy from engineer-corrected labels
(delayed, partial); request count, errors, p50/p95 latency in memory.
