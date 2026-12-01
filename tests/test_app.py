import sqlite3

import pytest
from fastapi.testclient import TestClient
from langchain_core.language_models.fake_chat_models import FakeListChatModel
from langchain_core.runnables import RunnableLambda

from app import answer, classifier
from app.api import create_app
from app.masking import mask
from app.retriever import Retriever, load_sections
from scripts.make_tickets import make_tickets

VPN = "VPN certificate error for remote users at Pune office. Call 9876543210."


@pytest.fixture(scope="session")
def model_path(tmp_path_factory):
    path = tmp_path_factory.mktemp("model") / "model.joblib"
    classifier.train(make_tickets(600), path)
    return path


@pytest.fixture(autouse=True)
def no_real_llm(monkeypatch):
    monkeypatch.delenv("OPSPILOT_MODEL", raising=False)


@pytest.fixture(scope="session")
def search():
    return Retriever(load_sections()).search


def test_masks_phone_and_email():
    out = mask("Mail ravi.k@example.com or call +91 98765 43210, server 10.0.0.5")
    assert out == "Mail <EMAIL> or call <PHONE>, server 10.0.0.5"


def test_search_finds_right_section(search):
    assert search(VPN)[0].metadata["section"] == "Gateway certificate error"


def test_search_returns_nothing_for_unrelated_text(search):
    assert search("What is the cafeteria lunch menu today?") == []


def test_resolve_masks_stores_and_cites(model_path, tmp_path):
    database = tmp_path / "t.db"
    with TestClient(create_app(database, model_path)) as client:
        body = client.post("/resolve", json={"text": VPN}).json()
    assert body["status"] == "documents_only"
    assert body["sources"][0]["file"] == "network_vpn.md"
    assert "9876543210" not in str(body)
    with sqlite3.connect(database) as con:
        stored = con.execute("SELECT text FROM tickets").fetchone()[0]
    assert "<PHONE>" in stored


@pytest.mark.parametrize(
    "reply, status",
    [
        ("Renew the gateway certificate [1].", "answered"),
        ("Just reboot everything.", "documents_only"),
        ("Do this [9].", "documents_only"),
        ("INSUFFICIENT_EVIDENCE", "no_evidence"),
    ],
)
def test_llm_answers_are_checked(search, reply, status):
    llm = FakeListChatModel(responses=[reply])
    assert answer.suggest(VPN, search(VPN), llm)["status"] == status


def test_llm_failure_falls_back(search):
    def broken(_):
        raise ConnectionError("model offline")

    result = answer.suggest(VPN, search(VPN), RunnableLambda(broken))
    assert result["status"] == "documents_only" and result["sources"]


def test_feedback_and_validation(model_path, tmp_path):
    with TestClient(create_app(tmp_path / "t.db", model_path)) as client:
        assert client.post("/resolve", json={"text": ""}).status_code == 422
        ticket_id = client.post("/resolve", json={"text": VPN}).json()["ticket_id"]
        good = {"ticket_id": ticket_id, "decision": "approve"}
        assert client.post("/feedback", json=good).status_code == 200
        assert client.post("/feedback", json={**good, "ticket_id": 999}).status_code == 404
        assert client.post("/feedback", json={**good, "decision": "x"}).status_code == 422
