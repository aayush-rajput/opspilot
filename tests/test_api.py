import pytest
from fastapi.testclient import TestClient

from app.api.main import create_app

VPN = "Ravi (9876543210): VPN certificate error at Pune office since 9 am, 40 users affected. mail ravi@corp.com"
ROOT = "/api/v1"


@pytest.fixture()
def client(model_path, tmp_path, knowledge_copy):
    app = create_app(db_url=f"sqlite:///{tmp_path}/t.db", model_path=model_path,
                     knowledge_dir=knowledge_copy, rate_limit=1000)
    with TestClient(app) as c:
        yield c


def test_health(client):
    body = client.get(f"{ROOT}/health").json()
    assert body["status"] == "ok" and body["db_backend"] == "sqlite" and body["chunks"] > 50


def test_analyze_masks_and_stores_masked_text_only(client):
    response = client.post(f"{ROOT}/tickets/analyze", json={"text": VPN})
    body = response.json()
    assert response.status_code == 200 and response.headers["X-Request-ID"]
    assert "9876543210" not in str(body) and "ravi@corp.com" not in str(body)
    assert body["needs_human_approval"] is True and body["recommendation"]["evidence"]
    stored = client.get(f"{ROOT}/tickets/{body['ticket_id']}").json()
    assert "<PHONE>" in stored["masked_text"] and "<EMAIL>" in stored["masked_text"]


def test_request_id_is_echoed(client):
    r = client.get(f"{ROOT}/health", headers={"X-Request-ID": "abc123"})
    assert r.headers["X-Request-ID"] == "abc123"


def test_caller_supplied_values_override_text(client):
    body = client.post(f"{ROOT}/tickets/analyze",
                       json={"text": "Printer has a paper jam on floor 3", "affected_users": 80}).json()
    assert body["triage"]["features"]["affected_users"] == 80
    assert body["triage"]["priority"]["level"] in {"high", "critical"}


def test_classify_endpoint(client):
    body = client.post(f"{ROOT}/tickets/classify", json={"text": VPN}).json()
    assert body["category"]["label"] and "routing" in body


def test_validation_errors_have_one_shape(client):
    r = client.post(f"{ROOT}/tickets/analyze", json={"text": "x"})
    assert r.status_code == 422
    error = r.json()["error"]
    assert error["code"] == "invalid_request" and error["request_id"] and error["details"]
    assert client.post(f"{ROOT}/tickets/analyze", json={"text": "a" * 5000}).status_code == 422
    assert client.get(f"{ROOT}/tickets/999").json()["error"]["code"] == "http_404"


def test_feedback_flow_and_masking(client):
    tid = client.post(f"{ROOT}/tickets/analyze", json={"text": VPN}).json()["ticket_id"]
    ok = client.post(f"{ROOT}/tickets/{tid}/feedback", json={
        "decision": "edit", "corrected_category": "network", "comment": "call 9123456789"})
    assert ok.status_code == 200
    saved = client.get(f"{ROOT}/tickets/{tid}").json()["feedback"][0]
    assert saved["corrected_category"] == "network" and "9123456789" not in saved["comment"]
    assert client.post(f"{ROOT}/tickets/999/feedback", json={"decision": "approve"}).status_code == 404
    bad = client.post(f"{ROOT}/tickets/{tid}/feedback", json={"decision": "approve", "corrected_category": "x"})
    assert bad.status_code == 422


def test_search_endpoint(client):
    body = client.post(f"{ROOT}/knowledge/search", json={"query": "VPN certificate expired"}).json()
    assert body["hits"] and body["hits"][0]["source_id"]


DOC = "# Wifi runbook\n\n## Weak wifi signal\n1. Move closer to the access point and test again."


def test_ingest_is_disabled_without_admin_key(client):
    r = client.post(f"{ROOT}/knowledge/ingest", json={"file_name": "network_wifi.md", "content": DOC})
    assert r.status_code == 403


def test_ingest_rules(client, monkeypatch):
    monkeypatch.setenv("OPSPILOT_ADMIN_KEY", "secret")
    url, payload = f"{ROOT}/knowledge/ingest", {"file_name": "network_wifi.md", "content": DOC}
    assert client.post(url, json=payload).status_code == 401
    assert client.post(url, json=payload, headers={"X-Admin-Key": "wrong"}).status_code == 401
    ok = client.post(url, json=payload, headers={"X-Admin-Key": "secret"})
    assert ok.status_code == 200 and ok.json()["chunks_total"] > 70
    assert client.post(url, json=payload, headers={"X-Admin-Key": "secret"}).status_code == 409
    pii = {**payload, "file_name": "network_pii.md", "content": DOC + "\nCall 9876543210"}
    assert client.post(url, json=pii, headers={"X-Admin-Key": "secret"}).status_code == 422
    for name in ("../evil.md", "other_thing.md", "network_UP.md"):
        r = client.post(url, json={**payload, "file_name": name}, headers={"X-Admin-Key": "secret"})
        assert r.status_code == 422
    found = client.post(f"{ROOT}/knowledge/search", json={"query": "weak wifi signal access point"}).json()
    assert any(h["source_id"].startswith("network_wifi") for h in found["hits"])


def test_rate_limit(model_path, tmp_path, knowledge_copy):
    app = create_app(db_url=f"sqlite:///{tmp_path}/r.db", model_path=model_path,
                     knowledge_dir=knowledge_copy, rate_limit=3)
    with TestClient(app) as c:
        codes = [c.get(f"{ROOT}/health").status_code for _ in range(5)]
    assert codes[:3] == [200] * 3 and codes[3] == 429


def test_metrics_summary(client):
    client.post(f"{ROOT}/tickets/analyze", json={"text": VPN})
    body = client.get(f"{ROOT}/metrics/summary").json()
    assert body["usage"]["tickets"] == 1
    assert body["drift"]["category"]["status"] == "insufficient_data"
    assert body["delayed_performance"]["status"] == "no_labels_yet"
