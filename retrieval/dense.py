"""Dense retrieval with sentence-transformers embeddings and a FAISS inner-product index.

Embeddings are cached on disk per model (``indexes/emb_<model>.npz``) keyed by a hash of
the passage text, so restricting the index to a tool subset (scaling experiments) or
rebuilding after small corpus changes only encodes what is new.
"""

from __future__ import annotations

import hashlib
import threading
from pathlib import Path

import faiss
import numpy as np

from core.data import Tool
from core.paths import INDEXES, ensure
from retrieval.text import tool_passages, tool_text_expanded

MODEL_ALIASES: dict[str, dict[str, str]] = {
    "bge": {"name": "BAAI/bge-base-en-v1.5", "query_prefix": "Represent this sentence for searching relevant passages: ", "passage_prefix": ""},
    "e5": {"name": "intfloat/e5-base-v2", "query_prefix": "query: ", "passage_prefix": "passage: "},
    "minilm": {"name": "sentence-transformers/all-MiniLM-L6-v2", "query_prefix": "", "passage_prefix": ""},
}

_MODELS: dict[tuple[str, str], object] = {}
_LOCK = threading.Lock()


def resolve_device(device: str | None) -> str:
    if device and device != "auto":
        return device
    try:
        import torch

        return "cuda" if torch.cuda.is_available() else "cpu"
    except ImportError:
        return "cpu"


def quiet_transformers() -> None:
    try:
        from transformers.utils import logging as hf_logging

        hf_logging.disable_progress_bar()
        hf_logging.set_verbosity_error()
    except ImportError:
        pass


def get_sentence_model(name: str, device: str):
    quiet_transformers()
    key = (name, device)
    with _LOCK:
        if key not in _MODELS:
            from sentence_transformers import SentenceTransformer

            _MODELS[key] = SentenceTransformer(name, device=device)
        return _MODELS[key]


def _h(text: str) -> str:
    return hashlib.sha1(text.encode("utf-8")).hexdigest()


class EmbeddingStore:
    """Text -> normalized vector cache for one model, persisted as .npz."""

    def __init__(self, model: str, device: str | None = None, batch_size: int = 64):
        spec = MODEL_ALIASES.get(model, {"name": model, "query_prefix": "", "passage_prefix": ""})
        self.alias = model
        self.model_name = spec["name"]
        self.query_prefix = spec["query_prefix"]
        self.passage_prefix = spec["passage_prefix"]
        self.device = resolve_device(device)
        self.batch_size = batch_size
        self.path = ensure(INDEXES) / f"emb_{self.model_name.replace('/', '__')}.npz"
        self._vecs: dict[str, np.ndarray] = {}
        self._queries: dict[str, np.ndarray] = {}
        self._dirty = False
        if self.path.exists():
            data = np.load(self.path)
            self._vecs = dict(zip(data["keys"].tolist(), data["vecs"]))

    @property
    def model(self):
        return get_sentence_model(self.model_name, self.device)

    def _encode(self, texts: list[str]) -> np.ndarray:
        vecs = self.model.encode(texts, batch_size=self.batch_size, normalize_embeddings=True, convert_to_numpy=True, show_progress_bar=False)
        return vecs.astype("float32")

    def passages(self, texts: list[str]) -> np.ndarray:
        keys = [_h(self.passage_prefix + t) for t in texts]
        missing = [i for i, k in enumerate(keys) if k not in self._vecs]
        if missing:
            new = self._encode([self.passage_prefix + texts[i] for i in missing])
            for i, v in zip(missing, new):
                self._vecs[keys[i]] = v
            self._dirty = True
        return np.stack([self._vecs[k] for k in keys]) if keys else np.zeros((0, 1), "float32")

    def query(self, text: str) -> np.ndarray:
        if text not in self._queries:
            self._queries[text] = self._encode([self.query_prefix + text])[0]
        return self._queries[text]

    def save(self) -> Path:
        if self._dirty and self._vecs:
            keys = np.array(list(self._vecs.keys()))
            np.savez(self.path, keys=keys, vecs=np.stack(list(self._vecs.values())))
            self._dirty = False
        return self.path


_STORES: dict[tuple[str, str], EmbeddingStore] = {}


def get_store(model: str, device: str | None = None) -> EmbeddingStore:
    key = (model, resolve_device(device))
    if key not in _STORES:
        _STORES[key] = EmbeddingStore(model, device)
    return _STORES[key]


class DenseRetriever:
    """FAISS IndexFlatIP over normalized vectors (cosine similarity).

    With expansion in ``multi_vector`` mode each synthetic query is its own vector and a
    tool's score is the max over its vectors; ``concat`` appends them to the tool text.
    """

    def __init__(self, model: str = "bge", device: str | None = None, expansion: bool = False, expansion_mode: str = "multi_vector"):
        self.store = get_store(model, device)
        self.name = f"dense_{model}"
        self.expansion = expansion
        self.expansion_mode = expansion_mode
        self.ids: list[str] = []
        self.owner: np.ndarray = np.zeros(0, dtype=int)
        self.index: faiss.Index | None = None

    def fit(self, tools: list[Tool]) -> "DenseRetriever":
        texts: list[str] = []
        owner: list[int] = []
        for i, t in enumerate(tools):
            if self.expansion and self.expansion_mode == "multi_vector":
                passages = tool_passages(t, True)
            else:
                passages = [tool_text_expanded(t, self.expansion)]
            texts += passages
            owner += [i] * len(passages)
        vecs = self.store.passages(texts)
        self.store.save()
        self.ids = [t.tool_id for t in tools]
        self.owner = np.array(owner)
        self.index = faiss.IndexFlatIP(vecs.shape[1])
        self.index.add(vecs)
        return self

    def search(self, query: str, top_n: int = 50) -> list[tuple[str, float]]:
        assert self.index is not None, "call fit() first"
        q = self.store.query(query)[None, :]
        n_vec = self.index.ntotal
        # search deeper when several vectors can belong to one tool
        depth = n_vec if n_vec <= 4096 else min(n_vec, top_n * 8)
        scores, idx = self.index.search(q, depth)
        best: dict[int, float] = {}
        for s, j in zip(scores[0], idx[0]):
            if j < 0:
                continue
            tool = int(self.owner[j])
            if tool not in best:
                best[tool] = float(s)
            if len(best) >= top_n:
                break
        return [(self.ids[i], s) for i, s in sorted(best.items(), key=lambda x: -x[1])]
