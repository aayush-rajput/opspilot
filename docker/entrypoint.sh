#!/bin/sh
set -e
# Build data and model on first start so the image works without local files.
[ -f data/tickets_clean.csv ] || { python scripts/make_tickets.py && python -m app.data_pipeline; }
[ -f models/classifier.joblib ] || python -m app.classifier
exec uvicorn app.api:app --host 0.0.0.0 --port 8000
