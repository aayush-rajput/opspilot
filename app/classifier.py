"""Baseline ticket classifier: TF-IDF + logistic regression.

Run:  python -m app.classifier
"""
from pathlib import Path

import joblib
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score
from sklearn.pipeline import Pipeline, make_pipeline

ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = ROOT / "data" / "tickets.csv"
MODEL_PATH = ROOT / "models" / "classifier.joblib"

# For each label, the column saying which wording template produced the text.
TARGETS = {"category": "issue_no", "priority": "impact_no"}


def build_pipeline() -> Pipeline:
    return make_pipeline(
        TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True),
        LogisticRegression(max_iter=1000, C=5.0),
    )


def train(data: pd.DataFrame, model_path: Path = MODEL_PATH) -> dict:
    """Score on held-out wording, then train on all rows and save."""
    models, scores = {}, {}
    for label, template_col in TARGETS.items():
        # Hold out the last template of each class, so test wording is unseen.
        held_out = data[template_col] == data[template_col].max()
        train_rows, test_rows = data[~held_out], data[held_out]
        model = build_pipeline().fit(train_rows["text"], train_rows[label])
        predicted = model.predict(test_rows["text"])
        scores[label] = f1_score(test_rows[label], predicted, average="macro")
        models[label] = build_pipeline().fit(data["text"], data[label])

    model_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(models, model_path)
    return scores


def load(model_path: Path = MODEL_PATH) -> dict:
    # Only load model files you created yourself: joblib can run code.
    if not model_path.exists():
        raise FileNotFoundError("No model found. Run: python -m app.classifier")
    return joblib.load(model_path)


def predict(models: dict, text: str) -> dict:
    result = {}
    for label, model in models.items():
        probabilities = model.predict_proba([text])[0]
        best = probabilities.argmax()
        result[label] = {
            "label": str(model.classes_[best]),
            "confidence": round(float(probabilities[best]), 3),
        }
    return result


if __name__ == "__main__":
    for name, score in train(pd.read_csv(DATA_PATH)).items():
        print(f"{name}: macro F1 on unseen wording = {score:.2f}")
    print(f"Saved model to {MODEL_PATH}")
