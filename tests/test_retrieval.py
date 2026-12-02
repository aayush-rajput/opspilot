import pytest

from app.retrieval.corpus import load_corpus
from app.retrieval.hybrid import MODES
from app.retrieval.keyword import tokenize

VPN = "VPN certificate error for remote users at Pune office"


def test_corpus_is_clean(retriever):
    report = retriever.report
    assert report["chunks"] == len(retriever.chunks) > 50
    assert report["empty_chunks"] == 0 and report["chunks_with_pii"] == 0
    assert report["files_missing_metadata"] == []


@pytest.mark.parametrize("mode", MODES)
def test_every_mode_finds_vpn_certificate_runbook(retriever, mode):
    hits = retriever.search(VPN, k=3, mode=mode, source_types={"runbook"})
    assert any(h.chunk.section == "Gateway certificate error" for h in hits)


def test_deprecated_documents_are_excluded_by_default(retriever):
    hits = retriever.search(VPN, k=10, source_types={"runbook"})
    assert all(h.chunk.status == "active" for h in hits)
    legacy = retriever.search(VPN, k=10, source_types={"runbook"}, include_deprecated=True)
    assert any(h.chunk.status == "deprecated" for h in legacy)


def test_unrelated_query_has_no_strong_evidence(retriever):
    hits = retriever.search("What is the cafeteria lunch menu today?", k=3)
    assert not any(h.strong for h in hits)


def test_category_filter(retriever):
    hits = retriever.search("cannot log in password", k=5, category="access")
    assert hits and all(h.chunk.category == "access" for h in hits)


def test_unreviewed_files_are_not_searchable(tmp_path, knowledge_copy):
    (knowledge_copy / "runbooks" / "software_new.md").write_text("# New\n\n## Thing\n1. Do it.\n")
    chunks, report = load_corpus(knowledge_copy)
    assert "software_new.md" in report["files_missing_metadata"]
    assert all(c.status != "active" for c in chunks if c.source_id.startswith("software_new"))


def test_tokenizer_drops_stopwords_and_stems():
    assert "the" not in tokenize("the printers are jammed")
