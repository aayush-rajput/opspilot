"""Text cleaning and structured features, shared by training and the API."""
import re

SITES = ["Pune", "Noida", "Hyderabad", "Chennai", "Mumbai", "Bengaluru", "Kolkata"]

PEOPLE = r"(?:users?|people|persons?|employees|staff|colleagues|customers|engineers|agents)"
AFFECTED = re.compile(rf"\b(\d{{1,6}})\s*\+?\s+(?:of\s+(?:our\s+|the\s+)?)?{PEOPLE}\b", re.I)
SINGLE = re.compile(r"\b(?:only (?:me|i am|i'm)|just me|single user|only my)\b", re.I)
ERROR_CODE = re.compile(r"\b(?:0x[0-9a-f]{4,8}|[A-Z]{2,5}-\d{2,6}|error\s+\d{3,6})\b", re.I)


def normalize(text: str) -> str:
    """Used as the vectorizer preprocessor, so training and serving always match."""
    return re.sub(r"\s+", " ", text).strip().lower()


def extract(text: str) -> dict:
    counts = [int(n) for n in AFFECTED.findall(text)]
    if not counts and SINGLE.search(text):
        counts = [1]
    site = next((s for s in SITES if re.search(rf"\b{s}\b", text, re.I)), None)
    return {
        "affected_users": max(counts) if counts else None,
        "site": site,
        "error_codes": ERROR_CODE.findall(text),
    }
