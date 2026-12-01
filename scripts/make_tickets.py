"""Create SYNTHETIC support tickets in data/tickets.csv.

This data only exists to get the pipeline running. Do not quote scores
measured on it as real-world results.
"""
import random
from pathlib import Path

import pandas as pd

ISSUES = {
    "network": [
        "VPN is not connecting from the {site} office",
        "Wifi keeps disconnecting on floor {n}",
        "Internet is very slow at the {site} branch",
        "Router at {site} is showing a red light",
        "Unable to reach the intranet, DNS lookup fails",
        "Remote users get a gateway certificate error on VPN",
    ],
    "access": [
        "My account is locked after wrong password attempts",
        "I forgot my password and cannot sign in",
        "MFA code is not arriving on my phone",
        "New joiner needs access to the shared drive",
        "Permission denied while opening the HR portal",
        "Single sign on keeps redirecting to the login page",
    ],
    "hardware": [
        "Laptop battery drains within an hour",
        "Printer on floor {n} shows a paper jam",
        "Monitor stays black after docking the laptop",
        "Keyboard keys are not responding",
        "Laptop is overheating and the fan is loud",
        "Docking station does not charge the laptop",
    ],
    "software": [
        "Outlook crashes when opening attachments",
        "Excel freezes while saving a large file",
        "Teams microphone is not detected in meetings",
        "Software update fails with an installation error",
        "Browser shows a blank page on the billing application",
        "Antivirus is blocking the reporting tool",
    ],
    "database": [
        "Database queries are timing out in the billing system",
        "Connection pool exhausted error in the order service",
        "Database disk space is almost full",
        "Nightly backup job failed for the customer database",
        "Replication lag is increasing on the reporting database",
        "Deadlock errors appear while updating orders",
    ],
}

IMPACTS = {
    "high": [
        "Whole team is blocked",
        "{n}0 users are affected",
        "Production is down",
        "Customers cannot place orders",
        "Urgent, business has stopped",
    ],
    "medium": [
        "A few colleagues have the same problem",
        "Work is slower than usual",
        "I have a workaround but it takes time",
        "It happens several times a day",
        "Needed before the end of the week",
    ],
    "low": [
        "Only I am affected",
        "Not urgent",
        "Please check when you are free",
        "It happened once",
        "Minor inconvenience",
    ],
}

SITES = ["Pune", "Noida", "Hyderabad", "Chennai", "Mumbai"]


def make_tickets(rows: int = 1500, seed: int = 42) -> pd.DataFrame:
    rng = random.Random(seed)
    records = []
    for _ in range(rows):
        category = rng.choice(list(ISSUES))
        issue_no = rng.randrange(len(ISSUES[category]))
        priority = rng.choice(list(IMPACTS))
        impact_no = rng.randrange(len(IMPACTS[priority]))
        text = f"{ISSUES[category][issue_no]}. {IMPACTS[priority][impact_no]}."
        records.append(
            {
                "text": text.format(site=rng.choice(SITES), n=rng.randint(2, 9)),
                "category": category,
                "priority": priority,
                # Template numbers let evaluation hold out unseen wording.
                "issue_no": issue_no,
                "impact_no": impact_no,
            }
        )
    return pd.DataFrame(records)


if __name__ == "__main__":
    out = Path(__file__).resolve().parents[1] / "data" / "tickets.csv"
    frame = make_tickets()
    frame.to_csv(out, index=False)
    print(f"Wrote {len(frame)} synthetic tickets to {out}")
