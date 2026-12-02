# Dataset card

| Item | Detail |
|---|---|
| Source | Synthetic, from `scripts/make_tickets.py` (AI-assisted, project-specific) |
| Task | Ticket category: network, access, hardware, software, database |
| Splits | By phrasing: 10 train, 3 validation, 3 test per category, so wording is not shared |
| Seed | 42 |
| Challenge set | `data/challenge_tickets.csv`, 40 hand-written tickets (AI-assisted), never used for fitting |

## Limitations
- Not real tickets. Scores say nothing about production performance.
- Few phrasings, one author, balanced classes, English only.
- No timestamps, so a time-based split is not possible.
- Public datasets still need a licence and label-quality check before use.

## Not done yet
- Random Forest / XGBoost: the data has no real metadata, so they are not justified yet.
- MLflow experiment tracking: planned with the delivery stage.
