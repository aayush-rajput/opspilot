"""Show how drift detection behaves on SIMULATED traffic.  Run: python -m scripts.monitoring_demo

Normal traffic: the held-out challenge tickets. Shifted traffic: only network tickets,
as if one outage flooded the desk. This demonstrates the mechanism; it is not production data.
"""
import json
from pathlib import Path

import pandas as pd

from app import classifier, monitoring

ROOT = Path(__file__).resolve().parents[1]


def predictions(bundle, texts):
    return [classifier.predict(bundle, t) | {"category": classifier.predict(bundle, t)["label"]} for t in texts]


def main() -> None:
    bundle = classifier.load()
    reference = bundle["reference"]
    frame = pd.read_csv(ROOT / "data" / "challenge_tickets.csv")
    normal = predictions(bundle, frame["text"].tolist())
    network = frame[frame["category"] == "network"]["text"].tolist()
    outage = predictions(bundle, (network * 5)[:40])  # repeated tickets to reach the minimum sample size
    report = {
        "normal_traffic": {"category": monitoring.category_drift(reference["category_share"], normal),
                           "confidence": monitoring.confidence_drift(reference["confidence"], normal)},
        "simulated_network_outage": {
            "category": monitoring.category_drift(reference["category_share"], outage),
            "confidence": monitoring.confidence_drift(reference["confidence"], outage)},
        "note": "Simulated traffic. The challenge set uses unseen phrasings, so a confidence alert on "
                "normal traffic is expected. PSI thresholds: <0.1 stable, 0.1-0.25 watch, >=0.25 alert.",
    }
    (ROOT / "reports").mkdir(exist_ok=True)
    (ROOT / "reports" / "monitoring_demo.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
