"""Which team receives each category (a fixed mapping, not a model)."""

TEAMS = {
    "network": "Network Operations",
    "access": "Identity and Access",
    "hardware": "Endpoint Support",
    "software": "Application Support",
    "database": "Database Administration",
}
FALLBACK_TEAM = "Service Desk (manual triage)"


def route(category: str, confident: bool) -> str:
    return TEAMS.get(category, FALLBACK_TEAM) if confident else FALLBACK_TEAM
