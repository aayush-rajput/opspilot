"""Optional MLflow logging. Does nothing unless mlflow is installed and OPSPILOT_MLFLOW=1."""
import os


def log_training(report: dict, experiment: str = "opspilot-classifier") -> bool:
    if os.getenv("OPSPILOT_MLFLOW") != "1":
        return False
    try:
        import mlflow
    except ImportError:
        print("mlflow not installed; skipping tracking (pip install -r requirements-extra.txt)")
        return False
    mlflow.set_experiment(experiment)
    with mlflow.start_run(run_name=report.get("version", "run")):
        selected = report["selected"]
        mlflow.log_params({"model": selected["model"], "setting": selected["setting"],
                           "threshold": selected["review_threshold"]})
        mlflow.log_metrics({"test_macro_f1": report["test"]["macro_f1"],
                            "challenge_macro_f1": report["challenge"]["macro_f1"],
                            "latency_p95_ms": report["latency_ms"]["p95"]})
        mlflow.log_dict(report, "evaluation.json")
    return True
