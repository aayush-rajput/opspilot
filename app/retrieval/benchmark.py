"""Compare retrieval variants on the gold query set.

Run:  python -m app.retrieval.benchmark
"""
import json
import platform
import time
from pathlib import Path

import numpy as np
import pandas as pd

from app.retrieval.corpus import KNOWLEDGE_DIR, load_corpus
from app.retrieval.embedders import get_embedder
from app.retrieval.hybrid import HybridRetriever

ROOT = Path(__file__).resolve().parents[2]
REPORT_DIR = ROOT / "reports"
K = 3

# (label, mode, chunk_size, overlap)
CONFIGS = [
    ("BM25 only", "bm25", None, 0),
    ("Vector only", "vector", None, 0),
    ("Hybrid (RRF)", "hybrid", None, 0),
    ("Hybrid + reranker", "hybrid_rerank", None, 0),
    ("Hybrid + reranker, chunks 300/50", "hybrid_rerank", 300, 50),
    ("Hybrid + reranker, chunks 200/40", "hybrid_rerank", 200, 40),
]


def unique_sources(hits, k: int) -> list[str]:
    order: list[str] = []
    for hit in hits:
        if hit.chunk.source_id not in order:
            order.append(hit.chunk.source_id)
    return order[:k]


def evaluate(retriever: HybridRetriever, gold: pd.DataFrame, mode: str) -> dict:
    recalls, precisions, ranks, times = [], [], [], []
    false_abstain = correct_abstain = 0
    failures = []
    positives = gold[gold["kind"] != "no_answer"]
    negatives = gold[gold["kind"] == "no_answer"]
    by_kind: dict[str, list[float]] = {}

    for row in positives.itertuples():
        relevant = set(row.relevant.split(";"))
        started = time.perf_counter()
        hits = retriever.search(row.query, k=10, mode=mode)
        times.append((time.perf_counter() - started) * 1000)
        found = unique_sources(hits, 10)
        top = found[:K]
        recall = len(relevant & set(top)) / len(relevant)
        recalls.append(recall)
        by_kind.setdefault(row.kind, []).append(recall)
        precisions.append(len(relevant & set(top)) / K)
        rank = next((i for i, s in enumerate(found, 1) if s in relevant), None)
        ranks.append(1 / rank if rank else 0.0)
        if not any(h.strong for h in hits[:K]):
            false_abstain += 1
        if not (relevant & set(top)):
            failures.append({"query": row.query, "expected": sorted(relevant), "got": top})

    for row in negatives.itertuples():
        started = time.perf_counter()
        hits = retriever.search(row.query, k=K, mode=mode)
        times.append((time.perf_counter() - started) * 1000)
        correct_abstain += not any(h.strong for h in hits)

    return {
        "recall_at_3": round(float(np.mean(recalls)), 3),
        "precision_at_3": round(float(np.mean(precisions)), 3),
        "mrr": round(float(np.mean(ranks)), 3),
        "recall_by_kind": {k: round(float(np.mean(v)), 3) for k, v in by_kind.items()},
        "wrongly_abstained": f"{false_abstain}/{len(positives)}",
        "correctly_abstained": f"{correct_abstain}/{len(negatives)}",
        "latency_ms_p50": round(float(np.percentile(times, 50)), 1),
        "latency_ms_p95": round(float(np.percentile(times, 95)), 1),
        "failures": failures,
    }


def run(root: Path = KNOWLEDGE_DIR) -> dict:
    gold = pd.read_csv(root / "retrieval_gold.csv").fillna("")
    embedder = get_embedder()
    results = []
    for label, mode, size, overlap in CONFIGS:
        chunks, report = load_corpus(root, size, overlap)
        retriever = HybridRetriever(chunks, embedder, report)
        outcome = evaluate(retriever, gold, mode)
        retriever.close()
        results.append({"config": label, "mode": mode, "chunks": report["chunks"], **outcome})
    return {
        "gold_queries": {"positive": int((gold["kind"] != "no_answer").sum()),
                         "no_answer": int((gold["kind"] == "no_answer").sum())},
        "k": K, "embedder": embedder.name, "reranker": "lexical-coverage",
        "environment": {"python": platform.python_version(), "machine": platform.machine(),
                        "cpus": __import__("os").cpu_count()},
        "results": results,
    }


def to_markdown(data: dict) -> str:
    lines = [
        "# Retrieval benchmark", "",
        f"Embedder: {data['embedder']}. Reranker: {data['reranker']} (a heuristic, not a cross-encoder). "
        f"Queries: {data['gold_queries']['positive']} with answers, "
        f"{data['gold_queries']['no_answer']} without. Metrics at K={data['k']}, "
        "computed on source sections or incidents, not chunks.", "",
        "The gold set was written by the project author who also wrote the corpus, so",
        "scores are optimistic and the set is small. Differences of a few points are noise.", "",
        "| Configuration | Chunks | Recall@3 | Precision@3 | MRR | Wrongly abstained | "
        "Correctly abstained | p50 ms | p95 ms |", "|---|---|---|---|---|---|---|---|---|",
    ]
    for r in data["results"]:
        lines.append(
            f"| {r['config']} | {r['chunks']} | {r['recall_at_3']} | {r['precision_at_3']} | "
            f"{r['mrr']} | {r['wrongly_abstained']} | {r['correctly_abstained']} | "
            f"{r['latency_ms_p50']} | {r['latency_ms_p95']} |"
        )
    lines += ["", "## Recall@3 by query type", "", "| Configuration | " + " | ".join(
        sorted({k for r in data["results"] for k in r["recall_by_kind"]})) + " |"]
    kinds = sorted({k for r in data["results"] for k in r["recall_by_kind"]})
    lines.append("|---" * (len(kinds) + 1) + "|")
    for r in data["results"]:
        lines.append(f"| {r['config']} | " + " | ".join(str(r["recall_by_kind"].get(k, "-")) for k in kinds) + " |")
    best = max(data["results"], key=lambda r: (r["recall_at_3"], r["mrr"]))
    lines += ["", "## Failure cases", "", f"Queries with no relevant source in the top 3 for "
              f"**{best['config']}**:", ""]
    lines += [f"- \"{f['query']}\" expected {f['expected']}, got {f['got']}" for f in best["failures"]] or ["- none"]
    lines += ["", f"Environment: Python {data['environment']['python']}, "
              f"{data['environment']['cpus']} CPUs, {data['environment']['machine']}. "
              "Latency is for this machine only."]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    outcome = run()
    REPORT_DIR.mkdir(exist_ok=True)
    (REPORT_DIR / "retrieval_benchmark.json").write_text(json.dumps(outcome, indent=2), encoding="utf-8")
    markdown = to_markdown(outcome)
    (REPORT_DIR / "retrieval_benchmark.md").write_text(markdown, encoding="utf-8")
    print(markdown)
