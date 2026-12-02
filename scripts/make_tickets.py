"""Create SYNTHETIC labelled tickets in data/tickets.csv.

Each phrasing belongs to exactly one split, so validation and test wording is
never seen in training. All phrasings share one author, so scores will still
be optimistic compared with real tickets.
"""
import random
from pathlib import Path

import pandas as pd

# Per category: the first 10 phrasings train, the next 3 validate, the last 3 test.
ISSUES = {
    "network": [
        "VPN is not connecting from the office",
        "Wifi keeps disconnecting on our floor",
        "Internet is very slow at the branch",
        "Router is showing a red light",
        "Unable to reach the intranet, DNS lookup fails",
        "VPN shows a gateway certificate error",
        "LAN cable is connected but there is no network",
        "Video calls drop because the network is unstable",
        "Cannot ping the file server from this subnet",
        "Firewall seems to block the vendor website",
        "Remote connection to office times out",
        "Packet loss is high between two sites",
        "Wireless signal is weak in the meeting room",
        "Getting limited connectivity on the corporate wifi",
        "Proxy is not letting pages load",
        "VPN tunnel drops every few minutes",
    ],
    "access": [
        "My account is locked after wrong password attempts",
        "I forgot my password and cannot sign in",
        "MFA code is not arriving on my phone",
        "New joiner needs access to the shared drive",
        "Permission denied while opening the HR portal",
        "Single sign on keeps redirecting to the login page",
        "Please reset the password for my email account",
        "I need admin rights for the project folder",
        "Authenticator app was lost with my old phone",
        "User role is missing in the finance application",
        "Login says my credentials are invalid",
        "Access card works but system account is disabled",
        "Please remove access for an employee who left",
        "Cannot log in because the password expired",
        "Request to join the security group for reports",
        "Verification prompt never appears during sign in",
    ],
    "hardware": [
        "Laptop battery drains within an hour",
        "Printer shows a paper jam",
        "Monitor stays black after docking the laptop",
        "Keyboard keys are not responding",
        "Laptop is overheating and the fan is loud",
        "Docking station does not charge the laptop",
        "Mouse pointer freezes randomly",
        "Headset produces no sound on one side",
        "Laptop screen is cracked",
        "Webcam is not working on the desktop",
        "Charger sparks when plugged in",
        "Scanner is not picking up documents",
        "Hard disk makes a clicking noise",
        "USB ports have stopped working",
        "Printer output is faded and streaked",
        "Machine does not power on at all",
    ],
    "software": [
        "Outlook crashes when opening attachments",
        "Excel freezes while saving a large file",
        "Teams microphone is not detected in meetings",
        "Software update fails with an installation error",
        "Browser shows a blank page on the billing application",
        "Antivirus is blocking the reporting tool",
        "PDF reader closes immediately after opening",
        "Application licence has expired",
        "Please install the design tool on my machine",
        "The timesheet app throws an unexpected exception",
        "Email client is not syncing new messages",
        "Spreadsheet macro stopped working after the upgrade",
        "The ERP screen hangs on submit",
        "Word document will not open and says it is corrupt",
        "Chat app shows messages very late",
        "Plugin disappeared from the code editor",
    ],
    "database": [
        "Database queries are timing out",
        "Connection pool exhausted error in the order service",
        "Database disk space is almost full",
        "Nightly backup job failed for the customer database",
        "Replication lag is increasing on the reporting database",
        "Deadlock errors appear while updating orders",
        "SQL report runs for hours without finishing",
        "Cannot connect to the database instance",
        "Table is locked and inserts are waiting",
        "Index rebuild failed on the sales schema",
        "Query performance dropped after the schema change",
        "Transaction log keeps growing very fast",
        "Restore of the database from backup is failing",
        "Stored procedure returns a timeout error",
        "Records are missing after the data migration job",
        "Read replica is out of sync",
    ],
}

OPENINGS = ["", "Hi team, ", "Hello, ", "Please help. ", "Issue: ", "Since morning, "]
IMPACTS = [
    "", "40 users are affected", "Only I am affected", "A few colleagues have the same problem",
    "The whole team is blocked", "Not urgent", "Needed before the end of the week",
    "It happens several times a day", "Please check soon",
]
SITES = ["", " at Pune", " at Noida", " at Hyderabad", " at Chennai", " at Mumbai"]


def split_for(number: int) -> str:
    return "train" if number < 10 else "validation" if number < 13 else "test"


def make_tickets(per_phrasing: int = 20, seed: int = 42) -> pd.DataFrame:
    rng = random.Random(seed)
    records = []
    for category, phrasings in ISSUES.items():
        for number, phrasing in enumerate(phrasings):
            for _ in range(per_phrasing):
                impact = rng.choice(IMPACTS)
                text = f"{rng.choice(OPENINGS)}{phrasing}{rng.choice(SITES)}."
                records.append(
                    {
                        "text": f"{text} {impact}." if impact else text,
                        "category": category,
                        "split": split_for(number),
                    }
                )
    return pd.DataFrame(records).sample(frac=1, random_state=seed).reset_index(drop=True)


if __name__ == "__main__":
    out = Path(__file__).resolve().parents[1] / "data" / "tickets.csv"
    frame = make_tickets()
    frame.to_csv(out, index=False)
    print(f"Wrote {len(frame)} synthetic tickets to {out}")
