"""Mask personal details before text is stored, indexed or sent to a model.

Emails and Indian mobile numbers use fixed patterns. Person names use
Microsoft Presidio with a medium spaCy model, which WILL miss some names
(see reports/privacy.md). IP addresses are kept for troubleshooting.
"""
import re
from collections import Counter
from functools import lru_cache

EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
PHONE = re.compile(r"(?<!\d)(?:\+91[\s-]?|0)?[6-9]\d{4}[\s-]?\d{5}(?!\d)")

# IT words that a general language model can mistake for a person's name.
NOT_NAMES = {
    "vpn", "wifi", "wi-fi", "outlook", "excel", "teams", "windows", "linux", "router",
    "printer", "laptop", "dns", "mfa", "sso", "jira", "oracle", "mysql", "postgres",
    "pune", "noida", "hyderabad", "chennai", "mumbai", "bengaluru", "kolkata",
    "email", "phone", "urgent", "hi", "hello", "team",
}
MIN_NAME_SCORE = 0.5


@lru_cache(maxsize=1)
def _analyzer():
    from presidio_analyzer import AnalyzerEngine
    from presidio_analyzer.nlp_engine import NlpEngineProvider

    engine = NlpEngineProvider(
        nlp_configuration={
            "nlp_engine_name": "spacy",
            "models": [{"lang_code": "en", "model_name": "en_core_web_md"}],
            "ner_model_configuration": {
                "model_to_presidio_entity_mapping": {"PERSON": "PERSON"},
                "labels_to_ignore": [
                    "CARDINAL", "DATE", "EVENT", "FAC", "GPE", "LANGUAGE", "LAW", "LOC",
                    "MONEY", "NORP", "ORDINAL", "ORG", "PERCENT", "PRODUCT", "QUANTITY",
                    "TIME", "WORK_OF_ART",
                ],
            },
        }
    ).create_engine()
    return AnalyzerEngine(nlp_engine=engine, supported_languages=["en"])


def _name_spans(text: str) -> list[tuple[int, int]]:
    found = _analyzer().analyze(text=text, language="en", entities=["PERSON"])
    spans = []
    for item in sorted(found, key=lambda r: r.start):
        words = text[item.start : item.end].lower().split()
        if item.score < MIN_NAME_SCORE or any(w.strip(".,:()") in NOT_NAMES for w in words):
            continue
        if "<" in text[item.start : item.end]:  # never re-mask a placeholder
            continue
        if not spans or item.start >= spans[-1][1]:
            spans.append((item.start, item.end))
    return spans


def mask_with_report(text: str) -> tuple[str, dict]:
    """Return masked text and how many of each entity were masked."""
    counts: Counter = Counter()
    for label, pattern in (("EMAIL", EMAIL), ("PHONE", PHONE)):
        text, n = pattern.subn(f"<{label}>", text)
        if n:
            counts[label] = n
    # Replace from the end so earlier positions stay correct.
    for start, end in reversed(_name_spans(text)):
        text = f"{text[:start]}<PERSON>{text[end:]}"
        counts["PERSON"] += 1
    return text, dict(counts)


def mask(text: str) -> str:
    return mask_with_report(text)[0]
