"""Category (model), priority (written policy), routing and features for one masked ticket."""
from app import classifier, features, priority, routing


def triage(bundle: dict, text: str, overrides: dict | None = None) -> dict:
    found = features.extract(text)
    for key in ("affected_users", "site"):  # values sent by the caller win over text parsing
        if (overrides or {}).get(key) is not None:
            found[key] = overrides[key]
    category = classifier.predict(bundle, text)
    urgency = priority.decide(text, found["affected_users"])
    reasons = []
    if not category["confident"]:
        reasons.append("low category confidence")
    if not urgency["impact_known"]:
        reasons.append("impact not stated")
    return {
        "category": category,
        "priority": urgency,
        "routing": routing.route(category["label"], category["confident"]),
        "features": found,
        "review_reasons": reasons,
    }
