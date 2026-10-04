"""Cross-encoder reranking of the top-N fused candidates (bge-reranker-base)."""

from __future__ import annotations

import threading

from core.data import Tool
from retrieval.dense import resolve_device
from retrieval.text import tool_text

_MODELS: dict[tuple[str, str], object] = {}
_LOCK = threading.Lock()


class CrossEncoderReranker:
    def __init__(self, model: str = "BAAI/bge-reranker-base", device: str | None = None, batch_size: int = 32, max_length: int = 256):
        self.model_name = model
        self.device = resolve_device(device)
        self.batch_size = batch_size
        self.max_length = max_length
        self._cache: dict[tuple[str, str], float] = {}

    @property
    def model(self):
        key = (self.model_name, self.device)
        with _LOCK:
            if key not in _MODELS:
                from sentence_transformers import CrossEncoder

                from retrieval.dense import quiet_transformers

                quiet_transformers()

                _MODELS[key] = CrossEncoder(self.model_name, device=self.device, max_length=self.max_length)
            return _MODELS[key]

    def score(self, query: str, tools: list[Tool]) -> list[float]:
        """Relevance probabilities in [0, 1] (sigmoid of the cross-encoder logit)."""
        todo = [t for t in tools if (query, t.tool_id) not in self._cache]
        if todo:
            pairs = [(query, tool_text(t)) for t in todo]
            scores = self.model.predict(pairs, batch_size=self.batch_size, show_progress_bar=False)
            for t, s in zip(todo, scores):
                self._cache[(query, t.tool_id)] = float(s)
        return [self._cache[(query, t.tool_id)] for t in tools]
