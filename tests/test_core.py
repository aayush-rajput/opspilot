"""Masking, priority policy, features, routing and the data pipeline."""
import pandas as pd
import pytest

from app import data_pipeline, features, priority, routing
from app.masking import mask, mask_with_report
from scripts.make_tickets import make_tickets


def test_masks_phone_and_email():
    out = mask("Mail ravi.k@example.com or call +91 98765 43210, server 10.0.0.5")
    assert out == "Mail <EMAIL> or call <PHONE>, server 10.0.0.5"


def test_masks_names_and_reports_counts():
    text, counts = mask_with_report("Priya Sharma (9876543210) cannot open Outlook")
    assert "Priya" not in text and "Outlook" in text
    assert counts == {"PHONE": 1, "PERSON": 1}


@pytest.mark.parametrize(
    "text, level",
    [
        ("Production is down", "critical"),
        ("150 users cannot log in", "critical"),
        ("VPN down since 9 am, 40 users affected", "high"),
        ("A few colleagues see this", "medium"),
        ("Printer jam on floor 3, only I am affected", "low"),
        ("Production is not down, not urgent", "low"),
    ],
)
def test_priority_policy(text, level):
    assert priority.decide(text, features.extract(text)["affected_users"])["level"] == level


def test_unknown_impact_is_flagged():
    result = priority.decide("Printer has a paper jam", None)
    assert result["level"] == "medium" and not result["impact_known"]


def test_features():
    found = features.extract("40 users at Pune see error 5003 since 9 am")
    assert found == {"affected_users": 40, "site": "Pune", "error_codes": ["error 5003"]}


def test_low_confidence_goes_to_manual_triage():
    assert routing.route("network", False) == routing.FALLBACK_TEAM
    assert routing.route("network", True) == "Network Operations"


def test_pipeline_rejects_bad_rows_and_masks():
    good = "Ravi Kumar (9876543210) cannot connect to VPN"
    rows = [
        (good, "network", "train"), (good, "network", "test"),
        (None, "network", "train"), ("Something odd happened", "unknown", "train"),
        ("Screen is black", "hardware", "train"), ("Screen is black", "software", "train"),
    ]
    clean, rejected, report = data_pipeline.process(
        pd.DataFrame(rows, columns=["text", "category", "split"])
    )
    assert len(clean) == 1 and clean.iloc[0]["split"] == "train"
    assert report["duplicates_removed"] == 1 and len(rejected) == 4
    assert "9876543210" not in clean.to_csv() + rejected.to_csv()


def test_splits_share_no_text():
    clean, _, _ = data_pipeline.process(make_tickets(per_phrasing=6))
    assert not clean["text"].str.lower().duplicated().any()
