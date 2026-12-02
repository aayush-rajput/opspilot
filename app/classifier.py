"""Compare ticket-category models, pick one on validation data, then test it once.

Run:  python -m app.classifier
"""
import json
import platform
import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.calibration import CalibratedClassifierCV
from sklearn.dummy import DummyClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score
from sklearn.pipeline import make_pipeline
from sklearn.svm import LinearSVC

from app.features import normalize

ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = ROOT / "data" / "tickets_clean.csv"
CHALLENGE_PATH = ROOT / "data" / "challenge_tickets.csv"
MODEL_PATH = ROOT / "models" / "classifier.joblib"
REPORT_DIR = ROOT / "reports"
SEED = 42
TARGET_ACCURACY = 0.9  # wanted accuracy among predictions accepted without review


def words() -> TfidfVectorizer:
    return TfidfVectorizer(preprocessor=normalize, ngram_range=(1, 2), sublinear_tf=True)


def characters() -> TfidfVectorizer:
    return TfidfVectorizer(
        preprocessor=normalize, analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True
    )


def candidates():
    """(name, setting, unfitted model). The simple baseline comes first."""
    yield "majority baseline", "-", make_pipeline(words(), DummyClassifier())
    for c in (0.5, 2.0, 8.0):
        yield "word TF-IDF + logistic regression", f"C={c}", make_pipeline(
            words(), LogisticRegression(C=c, max_iter=2000)
        )
        yield "char TF-IDF + logistic regression", f"C={c}", make_pipeline(
            characters(), LogisticRegression(C=c, max_iter=2000)
        )
    for c in (0.1, 0.5, 2.0):
        svm = CalibratedClassifierCV(LinearSVC(C=c, random_state=SEED), cv=5)
        yield "word TF-IDF + linear SVM", f"C={c}", make_pipeline(words(), svm)


def confidence_table(model, texts, labels) -> list[dict]:
    probabilities = model.predict_proba(texts)
    predicted = model.classes_[probabilities.argmax(axis=1)]
    confidence = probabilities.max(axis=1)
    correct = predicted == np.asarray(labels)
    table = []
    for threshold in (0.0, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9):
        kept = confidence >= threshold
        table.append(
            {
                "threshold": threshold,
                "coverage": round(float(kept.mean()), 3),
                "accuracy": round(float(correct[kept].mean()), 3) if kept.any() else None,
            }
        )
    return table


def calibration_error(model, texts, labels, bins: int = 10) -> float:
    """Expected calibration error: gap between confidence and actual accuracy."""
    probabilities = model.predict_proba(texts)
    confidence = probabilities.max(axis=1)
    correct = model.classes_[probabilities.argmax(axis=1)] == np.asarray(labels)
    which = np.minimum((confidence * bins).astype(int), bins - 1)
    error = sum(
        (which == b).mean() * abs(correct[which == b].mean() - confidence[which == b].mean())
        for b in range(bins)
        if (which == b).any()
    )
    return round(float(error), 3)


def choose_threshold(table: list[dict]) -> float:
    for row in table[1:]:
        if row["accuracy"] is not None and row["accuracy"] >= TARGET_ACCURACY:
            return row["threshold"]
    return table[-1]["threshold"]


def evaluate(model, frame: pd.DataFrame) -> dict:
    labels = sorted(model.classes_)
    predicted = model.predict(frame["text"])
    return {
        "rows": len(frame),
        "accuracy": round(accuracy_score(frame["category"], predicted), 3),
        "macro_f1": round(f1_score(frame["category"], predicted, average="macro"), 3),
        "per_class": classification_report(
            frame["category"], predicted, labels=labels, output_dict=True, zero_division=0
        ),
        "labels": labels,
        "confusion_matrix": confusion_matrix(
            frame["category"], predicted, labels=labels
        ).tolist(),
        "calibration_error": calibration_error(model, frame["text"], frame["category"]),
        "errors": [
            {"text": t, "actual": a, "predicted": str(p)}
            for t, a, p in zip(frame["text"], frame["category"], predicted, strict=False)
            if a != p
        ][:10],
    }


def train(data: pd.DataFrame, challenge: pd.DataFrame, model_path: Path = MODEL_PATH) -> dict:
    parts = {name: data[data["split"] == name] for name in ("train", "validation", "test")}
    fit_rows, valid = parts["train"], parts["validation"]

    results, best = [], None
    for name, setting, model in candidates():
        started = time.perf_counter()
        model.fit(fit_rows["text"], fit_rows["category"])
        seconds = time.perf_counter() - started
        score = f1_score(valid["category"], model.predict(valid["text"]), average="macro")
        results.append(
            {"model": name, "setting": setting, "validation_macro_f1": round(score, 3),
             "train_seconds": round(seconds, 3)}
        )
        if best is None or score > best[0]:  # a tie keeps the earlier candidate
            best = (score, name, setting, model)

    _, name, setting, model = best
    table = confidence_table(model, valid["text"], valid["category"])
    threshold = choose_threshold(table)

    timings = []
    for text in parts["test"]["text"].head(100):
        started = time.perf_counter()
        model.predict_proba([text])
        timings.append((time.perf_counter() - started) * 1000)

    report = {
        "selected": {"model": name, "setting": setting, "review_threshold": threshold},
        "candidates": results,
        "threshold_table_validation": table,
        "test": evaluate(model, parts["test"]),
        "challenge": evaluate(model, challenge),
        "latency_ms": {"p50": round(float(np.percentile(timings, 50)), 2),
                       "p95": round(float(np.percentile(timings, 95)), 2)},
        "environment": {"python": platform.python_version(), "sklearn": sklearn.__version__,
                        "seed": SEED},
    }
    model_path.parent.mkdir(parents=True, exist_ok=True)
    reference = {  # what training data looked like, used later for drift checks
        "category_share": {k: round(float(v), 4) for k, v in
                           fit_rows["category"].value_counts(normalize=True).items()},
        "confidence": [round(float(c), 4) for c in model.predict_proba(valid["text"]).max(axis=1)],
    }
    version = time.strftime("%Y%m%d-%H%M%S")
    joblib.dump({"model": model, "threshold": threshold, "selected": report["selected"],
                 "reference": reference, "version": version}, model_path)
    report["version"] = version
    report["model_size_kb"] = round(model_path.stat().st_size / 1024, 1)
    return report


def to_markdown(report: dict) -> str:
    chosen = report["selected"]
    lines = [
        "# Ticket category evaluation", "",
        "All data is synthetic or hand-written for this project. "
        "These are not real-world results.", "",
        f"Selected: **{chosen['model']}** ({chosen['setting']}), review threshold "
        f"{chosen['review_threshold']}. Dataset fingerprint: {report.get('fingerprint', '-')}.",
        "", "## Candidates (validation)", "",
        "| Model | Setting | Macro F1 | Train seconds |", "|---|---|---|---|",
    ]
    lines += [
        f"| {r['model']} | {r['setting']} | {r['validation_macro_f1']} | {r['train_seconds']} |"
        for r in report["candidates"]
    ]
    for key, title in (("test", "Test (unseen phrasings)"),
                       ("challenge", "Challenge set (different writing style)")):
        part = report[key]
        lines += [
            "", f"## {title}", "",
            f"Rows {part['rows']}, accuracy {part['accuracy']}, macro F1 {part['macro_f1']}, "
            f"calibration error {part['calibration_error']}.", "",
            "| Class | Precision | Recall | F1 | Count |", "|---|---|---|---|---|",
        ]
        for label in part["labels"]:
            row = part["per_class"][label]
            lines.append(
                f"| {label} | {row['precision']:.2f} | {row['recall']:.2f} | "
                f"{row['f1-score']:.2f} | {int(row['support'])} |"
            )
        lines += ["", "Confusion matrix (rows actual, columns predicted):", "",
                  "| | " + " | ".join(part["labels"]) + " |",
                  "|---" * (len(part["labels"]) + 1) + "|"]
        lines += [
            f"| {label} | " + " | ".join(map(str, row)) + " |"
            for label, row in zip(part["labels"], part["confusion_matrix"], strict=False)
        ]
        lines += ["", "Example errors:", ""]
        lines += [f"- {e['actual']} predicted as {e['predicted']}: {e['text']}"
                  for e in part["errors"][:5]] or ["- none"]
    lines += ["", "## Confidence threshold (validation)", "",
              "| Threshold | Share accepted | Accuracy of accepted |", "|---|---|---|"]
    lines += [f"| {r['threshold']} | {r['coverage']} | {r['accuracy']} |"
              for r in report["threshold_table_validation"]]
    lines += ["", f"Latency per ticket: p50 {report['latency_ms']['p50']} ms, p95 "
              f"{report['latency_ms']['p95']} ms. Model size {report['model_size_kb']} KB."]
    return "\n".join(lines) + "\n"


def load(model_path: Path = MODEL_PATH) -> dict:
    # Only load model files you created yourself: joblib can run code.
    if not model_path.exists():
        raise FileNotFoundError("No model found. Run: python -m app.classifier")
    bundle = joblib.load(model_path)
    if "threshold" not in bundle:
        raise ValueError("Old model file. Run: python -m app.classifier")
    return bundle


def predict(bundle: dict, text: str) -> dict:
    model = bundle["model"]
    probabilities = model.predict_proba([text])[0]
    best = probabilities.argmax()
    confidence = float(probabilities[best])
    return {
        "label": str(model.classes_[best]),
        "confidence": round(confidence, 3),
        "confident": confidence >= bundle["threshold"],
    }


if __name__ == "__main__":
    # Imported by name so the saved model refers to app.features, not __main__.
    data = pd.read_csv(DATA_PATH)
    result = train(data, pd.read_csv(CHALLENGE_PATH))
    from app import tracking  # optional MLflow logging, silent when not installed
    tracking.log_training(result)
    quality = REPORT_DIR / "data_quality.json"
    if quality.exists():
        result["fingerprint"] = json.loads(quality.read_text(encoding="utf-8"))["fingerprint"]
    REPORT_DIR.mkdir(exist_ok=True)
    (REPORT_DIR / "evaluation.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    (REPORT_DIR / "evaluation.md").write_text(to_markdown(result), encoding="utf-8")
    for row in result["candidates"]:
        print(f"{row['validation_macro_f1']:.3f}  {row['model']} {row['setting']}")
    print("Selected:", result["selected"])
    for key in ("test", "challenge"):
        print(f"{key}: macro F1 = {result[key]['macro_f1']}")
    print(f"Full report: {REPORT_DIR / 'evaluation.md'}")
