# Ticket category evaluation

All data is synthetic or hand-written for this project. These are not real-world results.

Selected: **char TF-IDF + logistic regression** (C=8.0), review threshold 0.9. Dataset fingerprint: 8908a8b5c3ef7c38.

## Candidates (validation)

| Model | Setting | Macro F1 | Train seconds |
|---|---|---|---|
| majority baseline | - | 0.065 | 0.057 |
| word TF-IDF + logistic regression | C=0.5 | 0.327 | 0.055 |
| char TF-IDF + logistic regression | C=0.5 | 0.535 | 0.185 |
| word TF-IDF + logistic regression | C=2.0 | 0.327 | 0.056 |
| char TF-IDF + logistic regression | C=2.0 | 0.536 | 0.194 |
| word TF-IDF + logistic regression | C=8.0 | 0.34 | 0.051 |
| char TF-IDF + logistic regression | C=8.0 | 0.548 | 0.215 |
| word TF-IDF + linear SVM | C=0.1 | 0.349 | 0.15 |
| word TF-IDF + linear SVM | C=0.5 | 0.358 | 0.203 |
| word TF-IDF + linear SVM | C=2.0 | 0.35 | 0.22 |

## Test (unseen phrasings)

Rows 295, accuracy 0.536, macro F1 0.495, calibration error 0.132.

| Class | Precision | Recall | F1 | Count |
|---|---|---|---|---|
| access | 0.51 | 0.68 | 0.58 | 60 |
| database | 0.68 | 0.67 | 0.67 | 60 |
| hardware | 0.58 | 0.67 | 0.62 | 57 |
| network | 0.55 | 0.66 | 0.60 | 59 |
| software | 0.00 | 0.00 | 0.00 | 59 |

Confusion matrix (rows actual, columns predicted):

| | access | database | hardware | network | software |
|---|---|---|---|---|---|
| access | 41 | 19 | 0 | 0 | 0 |
| database | 20 | 40 | 0 | 0 | 0 |
| hardware | 0 | 0 | 38 | 0 | 19 |
| network | 10 | 0 | 10 | 39 | 0 |
| software | 10 | 0 | 17 | 32 | 0 |

Example errors:

- software predicted as network: Hi team, Chat app shows messages very late. 40 users are affected.
- database predicted as access: Please help. Records are missing after the data migration job at Hyderabad. 40 users are affected.
- hardware predicted as software: Hi team, Machine does not power on at all at Chennai. A few colleagues have the same problem.
- network predicted as hardware: Proxy is not letting pages load at Chennai.
- access predicted as database: Hello, Request to join the security group for reports at Hyderabad.

## Challenge set (different writing style)

Rows 40, accuracy 0.825, macro F1 0.82, calibration error 0.171.

| Class | Precision | Recall | F1 | Count |
|---|---|---|---|---|
| access | 0.71 | 0.62 | 0.67 | 8 |
| database | 0.80 | 1.00 | 0.89 | 8 |
| hardware | 1.00 | 0.88 | 0.93 | 8 |
| network | 0.73 | 1.00 | 0.84 | 8 |
| software | 1.00 | 0.62 | 0.77 | 8 |

Confusion matrix (rows actual, columns predicted):

| | access | database | hardware | network | software |
|---|---|---|---|---|---|
| access | 5 | 1 | 0 | 2 | 0 |
| database | 0 | 8 | 0 | 0 | 0 |
| hardware | 0 | 0 | 7 | 1 | 0 |
| network | 0 | 0 | 0 | 8 | 0 |
| software | 2 | 1 | 0 | 0 | 5 |

Example errors:

- access predicted as network: our new intern still has no rights to the repo, needed by tomorrow
- access predicted as network: OTP never shows up so i cant sign in. happened once yesterday, no rush
- access predicted as database: login service is down and customers cannot sign in
- hardware predicted as network: 30 people cannot use the meeting room display
- software predicted as database: mail app not updating inbox, only me

## Confidence threshold (validation)

| Threshold | Share accepted | Accuracy of accepted |
|---|---|---|
| 0.0 | 1.0 | 0.573 |
| 0.3 | 0.901 | 0.564 |
| 0.4 | 0.625 | 0.497 |
| 0.5 | 0.485 | 0.599 |
| 0.6 | 0.328 | 0.729 |
| 0.7 | 0.126 | 0.784 |
| 0.8 | 0.065 | 0.789 |
| 0.9 | 0.0 | None |

Latency per ticket: p50 0.9 ms, p95 1.33 ms. Model size 170.8 KB.
