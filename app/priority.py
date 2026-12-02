"""Written priority policy. See docs/priority_policy.md.

Priority is a business rule (impact and urgency), so it is not learned from
ticket wording. Every result explains which rules matched.
"""
import re

LEVELS = ["low", "medium", "high", "critical"]

RULES = {
    "critical": [
        ("service or production down",
         r"\b(?:production|server|system|service|website|application|database)\s+"
         r"(?:is\s+|has\s+gone\s+|went\s+)?(?:down|stopped)\b"),
        ("business stopped", r"\bbusiness\s+(?:has\s+|is\s+)?stopped\b"),
        ("customers blocked", r"\bcustomers\s+(?:cannot|can't|are unable to)\b"),
        ("outage", r"\boutage\b"),
    ],
    "high": [
        ("whole group affected",
         r"\b(?:whole|entire)\s+(?:team|office|branch|floor|department)\b|\beveryone\b|"
         r"\bnobody can\b|\ball users\b"),
        ("team blocked", r"\b(?:we are|team is)\s+blocked\b"),
        ("possible security incident",
         r"\b(?:phishing|ransomware|malware|virus|hacked|compromised|data leak)\b"),
    ],
    "medium": [
        ("a few people affected", r"\b(?:few|some|several)\s+(?:colleagues|users|people)\b"),
        ("repeats", r"\b(?:keeps|intermittent(?:ly)?|several times)\b"),
        ("has a deadline", r"\b(?:deadline|by tomorrow|before (?:the )?end of)\b"),
        ("workaround in use", r"\bworkaround\b"),
    ],
    "low": [
        ("not urgent",
         r"\b(?:not urgent|no rush|whenever|when you are free|minor|happened once)\b"),
    ],
}

NEGATION = re.compile(r"\b(?:no|not|isn't|without)\s+(?:an?\s+)?$", re.I)


def _matches(level: str, text: str) -> list[str]:
    reasons = []
    for reason, pattern in RULES[level]:
        for match in re.finditer(pattern, text, re.I):
            if not NEGATION.search(text[: match.start()]):
                reasons.append(reason)
                break
    return reasons


def decide(text: str, affected_users: int | None) -> dict:
    found = {level: _matches(level, text) for level in LEVELS}
    if affected_users is not None:
        if affected_users >= 100:
            level = "critical"
        elif affected_users >= 10:
            level = "high"
        elif affected_users >= 2:
            level = "medium"
        else:
            level = "low"
        found[level].append(f"{affected_users} affected")

    for level in reversed(LEVELS):  # the most severe match wins
        if found[level]:
            return {"level": level, "reasons": found[level], "impact_known": True}
    return {"level": "medium", "reasons": ["impact not stated, default used"],
            "impact_known": False}
