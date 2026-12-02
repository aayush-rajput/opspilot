# OpsPilot (v1.0)

An IT-incident assistant. It masks personal data in a ticket, predicts category and priority, searches
runbooks and past incidents, checks service status, and drafts a **cited** recommendation for an engineer
to approve. It never executes anything: all tools are read-only and a human always decides.

## Run it (Windows PowerShell shown; Python 3.12 or 3.13)

```powershell
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python scripts/make_tickets.py          # synthetic tickets
python -m app.data_pipeline             # validate, mask, de-duplicate
python -m app.classifier                # train; writes reports/evaluation.md
pytest                                  # 61 tests
ruff check .
uvicorn app.api:app --reload            # http://127.0.0.1:8000/docs
```

macOS/Linux: use `source venv/bin/activate`. Run each command once.

In `/docs` open `POST /api/v1/tickets/analyze` and send:

```json
{"text": "Ravi (9876543210): VPN down at Pune office since 9 am, 40 users affected"}
```

Optional extras: `pip install -r requirements-extra.txt`. Copy `.env.example` to `.env` for settings.

## Endpoints (all under /api/v1)

| Method | Path | Purpose |
|---|---|---|
| POST | /tickets/analyze | full investigation (agent) |
| POST | /tickets/classify | category, priority, routing only |
| GET | /tickets/{id} | stored result and feedback |
| POST | /tickets/{id}/feedback | approve / edit / reject, corrected labels |
| POST | /knowledge/search | search runbooks and incidents |
| POST | /knowledge/ingest | add a runbook (needs `X-Admin-Key`; disabled unless `OPSPILOT_ADMIN_KEY` is set) |
| GET | /metrics/summary | usage, latency, drift, delayed accuracy |
| GET | /health | liveness and database check |

Errors share one shape: `{"error": {"code", "message", "request_id"}}`. Every response has `X-Request-ID`.

## How it works

`mask -> classify (model) + priority (written policy) + routing -> LangGraph agent
(plan -> gather tools -> validate evidence -> recommend | broaden | ask | escalate -> safety check)`.
See `docs/architecture.md` and `docs/decisions.md`.

## Measured results (all on synthetic data written for this project)

- Category classifier, unseen phrasings: accuracy 0.54, macro F1 0.50 (`reports/evaluation.md`). This is weak
  and stated as such; the "software" class is the worst. Low-confidence tickets go to manual triage.
- Retrieval (`reports/retrieval_benchmark.md`, 35 answerable + 8 unanswerable queries, written by the corpus
  author so optimistic): BM25 Recall@3 0.87; hybrid + lexical reranker 0.87; vector-only 0.62. **BM25 alone ties
  the full pipeline on this set**, and spaCy averaged vectors are a weak embedder. The default mode is
  `hybrid_rerank` for robustness on paraphrases, but this benchmark does not prove it is better. Re-run
  `python -m app.retrieval.benchmark` after switching to sentence-transformers.
- API latency on the build machine: p50 31 ms, p95 43 ms (`reports/api_latency.json`), no LLM.

## What was and was not tested

Tested here: all code paths in `pytest` (SQLite, embedded Qdrant, rule-based drafts, fake LLM), live API calls.
**Not tested here** (no network access to those services): sentence-transformers and cross-encoder paths,
a real Ollama model, Docker image build, `docker compose` with PostgreSQL and a Qdrant server, GitHub Actions.
The SQLAlchemy models are standard, but PostgreSQL has not been run.

## Known limits

- Training and evaluation data are synthetic; the service-status and failure-signal data are simulated.
- Name masking is imperfect (spaCy). A bare first name before a bracket, such as "Ravi (987...)", can be
  missed; emails and phones are caught by regex. Do not treat it as a compliance control.
- Evidence "support" for LLM text is a word-overlap check, not proof of faithfulness.
- Drift needs at least 30 recent tickets; PSI thresholds (0.1, 0.25) are conventions, not tuned.
- The in-memory rate limiter and health counters reset on restart and are per process.
