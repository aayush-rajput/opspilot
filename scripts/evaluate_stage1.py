"""Check the priority policy and name masking, and write reports.

Run:  python -m scripts.evaluate_stage1
"""
from pathlib import Path

import pandas as pd

from app import features, priority
from app.masking import mask

ROOT = Path(__file__).resolve().parents[1]

# (sentence, names that must disappear)
PRIVACY_CASES = [
    ("Ravi (9876543210): VPN down at Pune office", ["Ravi"]),
    ("Priya Sharma cannot open the HR portal", ["Priya Sharma"]),
    ("Please reset the password for Amit Verma", ["Amit Verma"]),
    ("My name is Sneha Iyer and my laptop is slow", ["Sneha Iyer"]),
    ("Ticket raised by John Smith about the printer", ["John Smith"]),
    ("Call Mohammed Irfan once the VPN works", ["Mohammed Irfan"]),
    ("ananya says Outlook crashes", ["ananya"]),
    ("User: Karthik Subramanian. Issue: account locked", ["Karthik Subramanian"]),
    ("Deepak from finance has no wifi", ["Deepak"]),
    ("Thanks, Fatima", ["Fatima"]),
    ("Harpreet Kaur needs access to the shared drive", ["Harpreet Kaur"]),
    ("Sourav Banerjee reports a database timeout", ["Sourav Banerjee"]),
]
NO_NAME_CASES = [
    "Outlook crashes when opening attachments",
    "Teams microphone is not detected",
    "VPN is down at the Hyderabad office",
    "Docking station does not charge the laptop",
    "Postgres replication lag is increasing",
    "Excel freezes while saving",
    "DNS lookup fails on the intranet",
    "Antivirus is blocking the reporting tool",
    "Hello, Keyboard keys are not responding",
    "Hello, Mouse pointer freezes randomly",
    "Hi team, Proxy is not letting pages load",
    "Please help. Scanner is not picking up documents",
    "Hi team, Browser shows a blank page",
    "Hello, Request to join the security group",
]


def privacy_report() -> str:
    missed = [(t, n) for t, names in PRIVACY_CASES for n in names if n in mask(t)]
    total = sum(len(names) for _, names in PRIVACY_CASES)
    wrong = [(t, mask(t)) for t in NO_NAME_CASES if mask(t) != t]
    lines = [
        "# Name masking check", "",
        "A small hand-written check, not a guarantee of privacy. These sentences were",
        "also used to choose the spaCy model (md over sm), so expect worse on new text.", "",
        f"- Names fully removed: {total - len(missed)} of {total}",
        f"- Sentences without names that were changed: {len(wrong)} of {len(NO_NAME_CASES)}",
        "", "## Missed or partly missed", "",
    ]
    lines += [f"- `{name}` in: {text}" for text, name in missed] or ["- none"]
    lines += ["", "## Wrongly masked", ""]
    lines += [f"- {before} -> {after}" for before, after in wrong] or ["- none"]
    return "\n".join(lines) + "\n"


def priority_report() -> str:
    data = pd.read_csv(ROOT / "data" / "challenge_tickets.csv")
    data["predicted"] = [
        priority.decide(t, features.extract(t)["affected_users"])["level"] for t in data["text"]
    ]
    correct = data["predicted"] == data["priority"]
    lines = [
        "# Priority policy check", "",
        "The same author wrote the rules, tickets and labels. This shows the rules are",
        "consistent with their examples. It is NOT an estimate of real-world accuracy.", "",
        f"Matching: {int(correct.sum())} of {len(data)}", "",
        "| Level | Found (recall) | Count |", "|---|---|---|",
    ]
    for level in priority.LEVELS:
        rows = data["priority"] == level
        lines.append(f"| {level} | {correct[rows].mean():.2f} | {int(rows.sum())} |")
    lines += ["", "## Mismatches", ""]
    lines += [
        f"- expected {r.priority}, got {r.predicted}: {r.text}"
        for r in data[~correct].itertuples()
    ] or ["- none"]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    out = ROOT / "reports"
    out.mkdir(exist_ok=True)
    for name, report in (("privacy", privacy_report()), ("priority", priority_report())):
        (out / f"{name}.md").write_text(report, encoding="utf-8")
        print(report)
