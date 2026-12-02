"""Drift (PSI), delayed performance from engineer corrections, and service health."""
import math
import threading
import time
from collections import deque

import numpy as np

PSI_WATCH, PSI_ALERT = 0.1, 0.25
MIN_SAMPLES = 30  # below this a drift number is noise, so say so instead of reporting one


def psi(expected: list[float], actual: list[float]) -> float:
    """Population Stability Index between two same-length share lists."""
    total = 0.0
    for e, a in zip(expected, actual, strict=False):
        e, a = max(e, 1e-4), max(a, 1e-4)
        total += (a - e) * math.log(a / e)
    return round(total, 4)


def level(value: float) -> str:
    return "alert" if value >= PSI_ALERT else "watch" if value >= PSI_WATCH else "stable"


def category_drift(reference_share: dict, recent: list[dict]) -> dict:
    if len(recent) < MIN_SAMPLES:
        return {"status": "insufficient_data", "samples": len(recent), "needed": MIN_SAMPLES}
    labels = sorted(set(reference_share) | {r["category"] for r in recent})
    expected = [reference_share.get(label, 0.0) for label in labels]
    counts = {label: 0 for label in labels}
    for r in recent:
        counts[r["category"]] += 1
    actual = [counts[label] / len(recent) for label in labels]
    value = psi(expected, actual)
    return {"status": level(value), "psi": value, "samples": len(recent)}


def confidence_drift(reference: list[float], recent: list[dict]) -> dict:
    if len(recent) < MIN_SAMPLES:
        return {"status": "insufficient_data", "samples": len(recent), "needed": MIN_SAMPLES}
    edges = np.linspace(0, 1, 6)
    ref = np.histogram(reference, edges)[0] / max(len(reference), 1)
    cur = np.histogram([r["confidence"] for r in recent], edges)[0] / len(recent)
    value = psi(list(ref), list(cur))
    return {"status": level(value), "psi": value, "samples": len(recent)}


def delayed_performance(pairs: list[dict]) -> dict:
    """Accuracy on tickets where an engineer supplied the true category. Late and partial by nature."""
    if not pairs:
        return {"status": "no_labels_yet"}
    correct = sum(p["predicted"] == p["actual"] for p in pairs)
    return {"status": "ok", "labelled": len(pairs), "accuracy": round(correct / len(pairs), 3),
            "note": "only tickets an engineer corrected or confirmed; not a random sample"}


class HealthRecorder:
    """Rolling request counts and latencies kept in memory (resets on restart)."""

    def __init__(self, window: int = 1000):
        self.latencies = deque(maxlen=window)
        self.errors = 0
        self.requests = 0
        self.lock = threading.Lock()
        self.started = time.time()

    def record(self, ms: float, error: bool) -> None:
        with self.lock:
            self.requests += 1
            self.errors += int(error)
            self.latencies.append(ms)

    def snapshot(self) -> dict:
        with self.lock:
            data = list(self.latencies)
            requests, errors = self.requests, self.errors
        out = {"requests": requests, "errors": errors, "uptime_s": round(time.time() - self.started)}
        if data:
            out.update(p50_ms=round(float(np.percentile(data, 50)), 1),
                       p95_ms=round(float(np.percentile(data, 95)), 1))
        return out
