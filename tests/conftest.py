import shutil

import pandas as pd
import pytest

from app import classifier, data_pipeline
from app import triage as triage_module
from app.agent.graph import Deps, Investigator
from app.agent.tools import Tools
from app.retrieval.corpus import KNOWLEDGE_DIR, load_corpus
from app.retrieval.embedders import get_embedder
from app.retrieval.hybrid import HybridRetriever
from scripts.make_tickets import make_tickets


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    for name in ("OPSPILOT_MODEL", "OPSPILOT_ADMIN_KEY", "QDRANT_URL", "DATABASE_URL"):
        monkeypatch.delenv(name, raising=False)


@pytest.fixture(scope="session")
def model_path(tmp_path_factory):
    path = tmp_path_factory.mktemp("model") / "model.joblib"
    clean, _, _ = data_pipeline.process(make_tickets(per_phrasing=6))
    classifier.train(clean, pd.read_csv(classifier.CHALLENGE_PATH), path)
    return path


@pytest.fixture(scope="session")
def bundle(model_path):
    return classifier.load(model_path)


@pytest.fixture(scope="session")
def retriever():
    chunks, report = load_corpus()
    return HybridRetriever(chunks, get_embedder(), report)


@pytest.fixture()
def knowledge_copy(tmp_path):
    target = tmp_path / "knowledge"
    shutil.copytree(KNOWLEDGE_DIR, target)
    return target


def fake_triage(label="network", confident=True, level="medium", users=None, site=None, impact_known=True):
    def run(text, overrides=None):
        return {
            "category": {"label": label, "confidence": 0.95 if confident else 0.4, "confident": confident},
            "priority": {"level": level, "impact_known": impact_known, "reasons": []},
            "routing": "Network Operations" if confident else "Service Desk (manual triage)",
            "features": {"affected_users": users, "site": site, "error_codes": []},
            "review_reasons": [],
        }
    return run


@pytest.fixture()
def make_investigator(retriever):
    def build(triage_fn=None, generator=None, fail_plan=None, **kwargs):
        tools = Tools(retriever, fail_plan=fail_plan)
        return Investigator(Deps(triage_fn or fake_triage(), tools, generator, **kwargs))
    return build


@pytest.fixture(scope="session")
def real_triage(bundle):
    return lambda text, overrides=None: triage_module.triage(bundle, text, overrides)
