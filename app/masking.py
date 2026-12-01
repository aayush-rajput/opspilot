"""Mask personal details before text is stored or sent to a model.

Starter version: emails and Indian mobile numbers only. Names are NOT masked
yet (add Microsoft Presidio for that). IP addresses are kept on purpose
because engineers need them to troubleshoot.
"""
import re

EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
PHONE = re.compile(r"(?<!\d)(?:\+91[\s-]?|0)?[6-9]\d{4}[\s-]?\d{5}(?!\d)")


def mask(text: str) -> str:
    text = EMAIL.sub("<EMAIL>", text)
    return PHONE.sub("<PHONE>", text)
