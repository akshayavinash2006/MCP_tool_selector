"""Build the offline indexes for the whole corpus.

    python -m scripts.build_index                    # BM25 + FAISS (bge, e5), with and without expansion
    python -m scripts.build_index --models bge --device cpu

Writes indexes/bm25[_exp].json (tokenized corpus), indexes/<model>[_exp].faiss (+ .ids.json)
and the embedding cache indexes/emb_<model>.npz that the Registry loads at startup.
Reports the wall time against the NFR (full re-index with expansion < 5 minutes).
"""

from __future__ import annotations

import argparse
import json
import time

import faiss

from core.data import load_tools
from core.paths import INDEXES, ensure
from retrieval.bm25 import BM25Retriever
from retrieval.dense import DenseRetriever, get_store
from retrieval.text import tokenize, tool_text_expanded


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--models", nargs="+", default=["bge", "e5"])
    ap.add_argument("--device", default="auto")
    ap.add_argument("--fresh", action="store_true", help="ignore the embedding cache (time a true rebuild)")
    args = ap.parse_args()

    tools = load_tools()
    ensure(INDEXES)
    t_all = time.perf_counter()
    for exp in (False, True):
        suffix = "_exp" if exp else ""
        t0 = time.perf_counter()
        BM25Retriever(expansion=exp).fit(tools)
        docs = {t.tool_id: tokenize(tool_text_expanded(t, exp)) for t in tools}
        (INDEXES / f"bm25{suffix}.json").write_text(json.dumps(docs), encoding="utf-8")
        print(f"bm25{suffix}: {len(docs)} docs in {time.perf_counter() - t0:.2f}s")
        for m in args.models:
            store = get_store(m, args.device)
            if args.fresh:
                store._vecs.clear()
            t0 = time.perf_counter()
            dr = DenseRetriever(m, device=args.device, expansion=exp).fit(tools)
            faiss.write_index(dr.index, str(INDEXES / f"{m}{suffix}.faiss"))
            (INDEXES / f"{m}{suffix}.ids.json").write_text(json.dumps({"ids": dr.ids, "owner": dr.owner.tolist()}), encoding="utf-8")
            print(f"{m}{suffix}: {dr.index.ntotal} vectors ({store.model_name}, {store.device}) in {time.perf_counter() - t0:.1f}s")
    total = time.perf_counter() - t_all
    print(f"total index build {total:.1f}s -> NFR (< 300 s): {'OK' if total < 300 else 'OVER'}")


if __name__ == "__main__":
    main()
