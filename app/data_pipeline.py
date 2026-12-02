"""Validate, mask and de-duplicate raw tickets before training.

Run:  python -m app.data_pipeline
"""
import hashlib
import json
from pathlib import Path

import pandas as pd

from app.features import normalize
from app.masking import mask
from app.routing import TEAMS

ROOT = Path(__file__).resolve().parents[1]
RAW_PATH = ROOT / "data" / "tickets.csv"
CLEAN_PATH = ROOT / "data" / "tickets_clean.csv"
QUARANTINE_PATH = ROOT / "data" / "tickets_quarantine.csv"
REPORT_PATH = ROOT / "reports" / "data_quality.json"

REQUIRED = ["text", "category", "split"]
SPLITS = {"train", "validation", "test"}


def process(raw: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    """Return clean rows, rejected rows (with a reason) and a quality report."""
    missing = [c for c in REQUIRED if c not in raw.columns]
    if missing:
        raise ValueError(f"Missing columns: {missing}")

    frame = raw[REQUIRED].copy()
    text = frame["text"].fillna("").astype(str).str.strip()
    reason = pd.Series("", index=frame.index)
    reason[~frame["split"].isin(SPLITS)] = "unknown split"
    reason[~frame["category"].isin(TEAMS)] = "unknown category"
    reason[(text.str.len() < 5) | (text.str.len() > 4000)] = "bad text length"

    # Mask rejected rows too: nothing unmasked is written to disk.
    frame["text"] = [mask(t) for t in text]
    rejected = frame[reason != ""].assign(reason=reason[reason != ""])
    clean = frame[reason == ""].copy()

    # The same text with two different labels cannot be trusted.
    clean["key"] = clean["text"].map(normalize)
    labels_per_key = clean.groupby("key")["category"].transform("nunique")
    conflicts = clean[labels_per_key > 1]
    rejected = pd.concat([rejected, conflicts[REQUIRED].assign(reason="conflicting labels")])
    clean = clean[labels_per_key == 1]

    # De-duplicate, keeping the training copy so evaluation never repeats it.
    order = clean["split"].map({"train": 0, "validation": 1, "test": 2})
    before = len(clean)
    clean = clean.loc[order.sort_values(kind="stable").index].drop_duplicates("key")
    clean = clean[REQUIRED].reset_index(drop=True)

    fingerprint = hashlib.sha256(
        clean.sort_values(REQUIRED).to_csv(index=False, lineterminator="\n").encode()
    ).hexdigest()[:16]
    report = {
        "input_rows": len(raw),
        "rejected_rows": len(rejected),
        "rejection_reasons": rejected["reason"].value_counts().to_dict(),
        "duplicates_removed": before - len(clean),
        "clean_rows": len(clean),
        "rows_per_split": clean["split"].value_counts().to_dict(),
        "rows_per_category": clean["category"].value_counts().to_dict(),
        "fingerprint": fingerprint,
    }
    return clean, rejected, report


if __name__ == "__main__":
    clean, rejected, report = process(pd.read_csv(RAW_PATH))
    clean.to_csv(CLEAN_PATH, index=False)
    rejected.to_csv(QUARANTINE_PATH, index=False)
    REPORT_PATH.parent.mkdir(exist_ok=True)
    REPORT_PATH.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
