"""Keyword (BM25) search over runbook sections.

This is the baseline. Vector search and reranking get compared against it next.
"""
import re
from pathlib import Path

from langchain_core.documents import Document
from langchain_text_splitters import MarkdownHeaderTextSplitter
from rank_bm25 import BM25Okapi

RUNBOOK_DIR = Path(__file__).resolve().parents[1] / "data" / "runbooks"

STOPWORDS = set(
    "a an and are as at be been but by can cannot do does for from get has have i if in is it "
    "its me my not of on only or our please so that the their then there this to was we when "
    "while will with you your after all also any still keeps shows showing users user team "
    "affected problem issue error".split()
)

# A section must share at least this many distinct words with the ticket.
MIN_MATCHED_TERMS = 2


def tokenize(text: str) -> list[str]:
    return [w for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOPWORDS]


def load_sections(folder: Path = RUNBOOK_DIR) -> list[Document]:
    """One Document per '##' section. File names look like category_topic.md."""
    splitter = MarkdownHeaderTextSplitter([("#", "title"), ("##", "section")])
    sections = []
    for path in sorted(folder.glob("*.md")):
        for part in splitter.split_text(path.read_text(encoding="utf-8")):
            if "section" not in part.metadata:
                continue
            part.metadata.update(source=path.name, category=path.stem.split("_")[0])
            sections.append(part)
    if not sections:
        raise ValueError(f"No runbook sections found in {folder}")
    return sections


class Retriever:
    def __init__(self, sections: list[Document]):
        self.sections = sections
        self.tokens = [
            tokenize(f"{d.metadata['title']} {d.metadata['section']} {d.page_content}")
            for d in sections
        ]
        self.index = BM25Okapi(self.tokens)

    def search(self, query: str, category: str | None = None, k: int = 3) -> list[Document]:
        query_terms = tokenize(query)
        scores = self.index.get_scores(query_terms)
        hits = []
        for doc, words, score in zip(self.sections, self.tokens, scores):
            if category and doc.metadata["category"] != category:
                continue
            matched = set(query_terms) & set(words)
            if len(matched) >= MIN_MATCHED_TERMS:
                hits.append((float(score), doc))
        hits.sort(key=lambda pair: pair[0], reverse=True)
        return [
            Document(page_content=d.page_content, metadata={**d.metadata, "score": round(s, 2)})
            for s, d in hits[:k]
        ]
