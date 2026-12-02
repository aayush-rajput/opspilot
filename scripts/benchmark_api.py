"""Measure /tickets/analyze latency on this machine.  Run: python -m scripts.benchmark_api"""
import json
import tempfile
import time
from pathlib import Path

import numpy as np
import pandas as pd
from fastapi.testclient import TestClient

from app.api.main import create_app

ROOT = Path(__file__).resolve().parents[1]


def main(n: int = 60) -> None:
    texts = pd.read_csv(ROOT / "data" / "challenge_tickets.csv")["text"].head(n).tolist()
    with tempfile.TemporaryDirectory() as tmp, TestClient(
            create_app(db_url=f"sqlite:///{tmp}/bench.db", rate_limit=10_000)) as client:
        client.post("/api/v1/tickets/analyze", json={"text": texts[0]})  # warm-up, not counted
        times = []
        for text in texts:
            started = time.perf_counter()
            assert client.post("/api/v1/tickets/analyze", json={"text": text}).status_code == 200
            times.append((time.perf_counter() - started) * 1000)
    result = {"requests": len(times), "p50_ms": round(float(np.percentile(times, 50)), 1),
              "p95_ms": round(float(np.percentile(times, 95)), 1),
              "note": "single process, in-process client, SQLite, spaCy embedder, no LLM; your machine will differ"}
    (ROOT / "reports").mkdir(exist_ok=True)
    (ROOT / "reports" / "api_latency.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(result)


if __name__ == "__main__":
    main()
