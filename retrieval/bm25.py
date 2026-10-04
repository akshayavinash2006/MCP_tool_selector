"""Sparse retrieval with Okapi BM25 over name + description + parameter names."""

from __future__ import annotations

import numpy as np
from rank_bm25 import BM25Okapi

from core.data import Tool
from retrieval.text import tokenize, tool_text_expanded


class BM25Retriever:
    name = "bm25"

    def __init__(self, k1: float = 1.5, b: float = 0.75, stopwords: bool = True, expansion: bool = False):
        self.k1, self.b, self.stopwords, self.expansion = k1, b, stopwords, expansion
        self.ids: list[str] = []
        self._bm25: BM25Okapi | None = None

    def fit(self, tools: list[Tool]) -> "BM25Retriever":
        self.ids = [t.tool_id for t in tools]
        corpus = [tokenize(tool_text_expanded(t, self.expansion), self.stopwords) or ["_empty_"] for t in tools]
        self._bm25 = BM25Okapi(corpus, k1=self.k1, b=self.b)
        return self

    def search(self, query: str, top_n: int = 50) -> list[tuple[str, float]]:
        assert self._bm25 is not None, "call fit() first"
        q = tokenize(query, self.stopwords)
        if not q:
            return []
        scores = self._bm25.get_scores(q)
        order = np.argsort(-scores, kind="stable")[:top_n]
        return [(self.ids[i], float(scores[i])) for i in order if scores[i] > 0]
