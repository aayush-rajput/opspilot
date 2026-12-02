"""Keyword search (BM25) and a term-coverage score that is also used to judge evidence."""
import math
import re

import numpy as np
from rank_bm25 import BM25Okapi

STOPWORDS = set(
    "a an and are as at be been but by can cannot could do does for from get got has have how i "
    "if in is it its me my not of on only or our please so than that the their then there these "
    "they this to was we what when where which while who why will with would you your after all "
    "also any still keeps keep shows showing show users user team affected problem issue error "
    "since am pm morning today yesterday tomorrow urgent hello hi help need needs many much some "
    "person phone email next good near every".split()
)
PLACEHOLDERS = {"person", "phone", "email"}


def stem(word: str) -> str:
    """Very small plural stripper: connections -> connection (not status or access)."""
    return word[:-1] if len(word) > 3 and word.endswith("s") and not word.endswith(("ss", "us")) else word


def tokenize(text: str) -> list[str]:
    words = re.findall(r"[a-z0-9]+", text.lower())
    return [
        stem(w) for w in words
        if w not in STOPWORDS and w not in PLACEHOLDERS and not (w.isdigit() and len(w) < 3)
    ]


class KeywordIndex:
    def __init__(self, texts: list[str]):
        self.tokens = [tokenize(t) for t in texts]
        self.bm25 = BM25Okapi(self.tokens)
        self.size = len(texts)
        self.doc_freq: dict[str, int] = {}
        for tokens in self.tokens:
            for term in set(tokens):
                self.doc_freq[term] = self.doc_freq.get(term, 0) + 1

    def scores(self, query: str) -> np.ndarray:
        return np.asarray(self.bm25.get_scores(tokenize(query)), dtype=float)

    def idf(self, term: str) -> float:
        """Rare terms weigh more. Terms missing from the corpus weigh the most."""
        n = self.doc_freq.get(term, 0)
        return math.log(1 + (self.size - n + 0.5) / (n + 0.5))

    def coverage(self, query_terms: set[str], doc_terms: set[str]) -> tuple[float, int]:
        """Share of the query's weight found in the document, and how many terms matched."""
        total = sum(self.idf(t) for t in query_terms)
        if not query_terms or total == 0:
            return 0.0, 0
        matched = query_terms & doc_terms
        return sum(self.idf(t) for t in matched) / total, len(matched)
