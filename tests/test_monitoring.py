import json

from app import monitoring, tracking


def test_psi_is_zero_for_identical_and_large_for_shifted():
    assert monitoring.psi([0.5, 0.5], [0.5, 0.5]) == 0
    assert monitoring.psi([0.5, 0.5], [0.95, 0.05]) > monitoring.PSI_ALERT


def test_drift_needs_enough_samples():
    out = monitoring.category_drift({"network": 1.0}, [{"category": "network"}] * 5)
    assert out["status"] == "insufficient_data"


def test_category_drift_detects_shift():
    reference = {"network": 0.5, "access": 0.5}
    stable = [{"category": "network"}] * 30 + [{"category": "access"}] * 30
    shifted = [{"category": "network"}] * 55 + [{"category": "access"}] * 5
    assert monitoring.category_drift(reference, stable)["status"] == "stable"
    assert monitoring.category_drift(reference, shifted)["status"] == "alert"


def test_confidence_drift():
    reference = [0.9] * 100
    low = [{"confidence": 0.3}] * 40
    assert monitoring.confidence_drift(reference, low)["status"] == "alert"


def test_delayed_performance():
    assert monitoring.delayed_performance([])["status"] == "no_labels_yet"
    pairs = [{"predicted": "a", "actual": "a"}, {"predicted": "a", "actual": "b"}]
    assert monitoring.delayed_performance(pairs)["accuracy"] == 0.5


def test_health_recorder():
    h = monitoring.HealthRecorder()
    for ms in (10, 20, 30):
        h.record(ms, error=ms == 30)
    snap = h.snapshot()
    assert snap["requests"] == 3 and snap["errors"] == 1 and snap["p50_ms"] == 20


def test_tracking_is_off_by_default():
    assert tracking.log_training({}) is False


def test_mlflow_logging_when_enabled(tmp_path, monkeypatch):
    mlflow = __import__("pytest").importorskip("mlflow")
    monkeypatch.setenv("OPSPILOT_MLFLOW", "1")
    monkeypatch.setenv("MLFLOW_ALLOW_FILE_STORE", "true")  # test only; use a DB backend for real work
    mlflow.set_tracking_uri(f"file://{tmp_path}/mlruns")
    report = {"version": "t", "selected": {"model": "m", "setting": "s", "review_threshold": 0.9},
              "test": {"macro_f1": 0.5}, "challenge": {"macro_f1": 0.8}, "latency_ms": {"p95": 1.0}}
    assert tracking.log_training(report) is True
    assert json.dumps(report)
