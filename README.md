# OpsPilot (version 0.1)

Takes an IT ticket, masks contact details, predicts category and priority, finds
matching runbook sections and (optionally) drafts a cited fix for an engineer to review.

## Run it (Python 3.13 was used for testing)

```bash
python -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt
python scripts/make_tickets.py    # creates synthetic data
python -m app.classifier          # trains and scores the model
pytest -q
uvicorn app.api:app --reload      # open http://127.0.0.1:8000/docs
```

In `/docs`, open `POST /resolve`, press **Try it out** and send:

```json
{"text": "Ravi (9876543210): VPN down at Pune office since 9 am, 40 users affected"}
```

### Optional: add an LLM

Install Ollama, pull a chat model your laptop can run, then set `OPSPILOT_MODEL`
to its name before starting the API.

```bash
export OPSPILOT_MODEL=<model-name>      # PowerShell: $env:OPSPILOT_MODEL="<model-name>"
```

Without it, `/resolve` returns the matching sources (`documents_only`).

## Files

| File | Purpose |
|---|---|
| `app/masking.py` | Hides emails and phone numbers |
| `app/classifier.py` | TF-IDF + logistic regression |
| `app/retriever.py` | Splits runbooks by section, BM25 search |
| `app/answer.py` | Prompt, LLM call, citation check, fallback |
| `app/db.py` | SQLite tickets and feedback |
| `app/api.py` | `/health`, `/classify`, `/resolve`, `/feedback` |

## Current limits

- Tickets and runbooks are made-up samples.
- Names are not masked.
- Keyword search only: synonyms can be missed.
- The citation check confirms a source number exists, not that the claim is true.
- Feedback is recorded; the system never performs any action on real systems.
- No login or rate limiting on the API.

## Next steps

1. Vector search and hybrid ranking, compared against BM25
2. Reranker and an evaluation question set
3. LangGraph agent with a read-only SQL tool and an approval pause
4. DistilBERT compared against the baseline classifier
5. Presidio, drift monitoring, Docker, Streamlit screen
