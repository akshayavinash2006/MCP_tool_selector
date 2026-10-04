"""Write the small experiment configs in configs/ (each is a diff on top of a base).

Kept as code so the whole experiment grid is visible in one place:
    python -m scripts.make_configs
"""

from __future__ import annotations

import yaml

from core.paths import CONFIGS

CONFIGS_SPEC: dict[str, tuple[str, str, dict]] = {
    # name: (base, comment, overrides)
    "baseline_all": ("_defaults", "No retrieval: all N tool schemas go into the prompt.", {"agent": {"mode": "baseline"}}),
    "bm25": ("_defaults", "BM25 -> top-k.", {"retrieval": {"rankers": ["bm25"]}}),
    "dense_bge": ("_defaults", "bge embeddings -> FAISS cosine -> top-k.", {"retrieval": {"rankers": ["dense"], "dense": {"models": ["bge"]}}}),
    "dense_e5": ("_defaults", "e5 embeddings (query:/passage: prefixes) -> FAISS -> top-k.", {"retrieval": {"rankers": ["dense"], "dense": {"models": ["e5"]}}}),
    "hybrid_rrf": ("_defaults", "BM25 + best dense (bge; switch if tune_dev says e5) fused with RRF (k=60, 50 candidates each).",
                   {"retrieval": {"rankers": ["bm25", "dense"], "dense": {"models": ["bge"]}}}),
    "hybrid_rrf_all": ("_defaults", "Extra comparison: BM25 + both dense models fused with RRF.",
                       {"retrieval": {"rankers": ["bm25", "dense"], "dense": {"models": ["bge", "e5"]}}}),
    "hybrid_rerank": ("hybrid_rrf", "hybrid_rrf top-30 -> bge-reranker-base -> top-k.", {"retrieval": {"rerank": {"enabled": True, "top_n": 30}}}),
    "bm25_expansion": ("bm25", "+expansion", {"retrieval": {"expansion": {"enabled": True}}}),
    "dense_bge_expansion": ("dense_bge", "+expansion", {"retrieval": {"expansion": {"enabled": True}}}),
    "dense_e5_expansion": ("dense_e5", "+expansion", {"retrieval": {"expansion": {"enabled": True}}}),
    "hybrid_rrf_expansion": ("hybrid_rrf", "+expansion", {"retrieval": {"expansion": {"enabled": True}}}),
    "hybrid_rerank_expansion": ("hybrid_rerank", "Full system (reference point for ablations).", {"retrieval": {"expansion": {"enabled": True}}}),
    "hybrid_rerank_expansion_tuned": ("hybrid_rerank_expansion", "Dev-tuned (scripts/tune_dev.py -> results/tuning.json): RRF k=10, rerank depth 10.",
                                      {"retrieval": {"fusion": {"k": 10}, "rerank": {"top_n": 10}}}),
    "hybrid_rrf_decompose": ("hybrid_rrf", "+decompose", {"retrieval": {"decompose": {"enabled": True}}}),
    "hybrid_rerank_decompose": ("hybrid_rerank", "+decompose", {"retrieval": {"decompose": {"enabled": True}}}),
    "hybrid_rerank_expansion_decompose": ("hybrid_rerank_expansion", "+decompose", {"retrieval": {"decompose": {"enabled": True}}}),
    "hybrid_rerank_expansion_fallback": ("hybrid_rerank_expansion", "+fallback (FR-15), threshold tuned on dev.",
                                         {"retrieval": {"fallback": {"enabled": True, "threshold": "auto"}}}),
    "ablation_no_bm25": ("hybrid_rerank_expansion", "Ablation: remove BM25.", {"retrieval": {"rankers": ["dense"]}}),
    "ablation_no_dense": ("hybrid_rerank_expansion", "Ablation: remove dense retrieval.", {"retrieval": {"rankers": ["bm25"]}}),
    "ablation_no_rerank": ("hybrid_rerank_expansion", "Ablation: remove the cross-encoder.", {"retrieval": {"rerank": {"enabled": False}}}),
    "ablation_no_expansion": ("hybrid_rerank_expansion", "Ablation: remove description expansion.", {"retrieval": {"expansion": {"enabled": False}}}),
    "agent_prefetch": ("hybrid_rerank_expansion_tuned", "Retrieval agent variant: harness preloads the top-k before the first LLM call.",
                       {"agent": {"mode": "prefetch"}}),
    # LLM choices (pass with --llm-config; only their llm/tokens sections are used)
    "llm_ollama": ("_defaults", "Ollama: `ollama pull qwen2.5:7b` first.",
                   {"llm": {"provider": "ollama", "model": "qwen2.5:7b"}, "tokens": {"tokenizer": "Qwen/Qwen2.5-7B-Instruct"}}),
    "llm_groq": ("_defaults", "Groq OpenAI-compatible API; set GROQ_API_KEY (in .env). Free tier: ~8K tokens/min, 1000 requests/day.",
                 {"llm": {"provider": "openai_compat", "base_url": "https://api.groq.com/openai/v1", "api_key_env": "GROQ_API_KEY",
                          "model": "qwen/qwen3.8-27b", "max_context": 131072}, "tokens": {"tokenizer": "tiktoken:cl100k_base"}}),
    "llm_qwen_1_5b": ("_defaults", "Smaller local model.", {"llm": {"model": "Qwen/Qwen2.5-1.5B-Instruct"}, "tokens": {"tokenizer": "Qwen/Qwen2.5-1.5B-Instruct"}}),
    "llm_qwen_7b": ("_defaults", "Needs >= 16 GB VRAM in bf16.", {"llm": {"model": "Qwen/Qwen2.5-7B-Instruct"}, "tokens": {"tokenizer": "Qwen/Qwen2.5-7B-Instruct"}}),
    "llm_mock": ("_defaults", "Deterministic heuristic stand-in for plumbing tests. Never report its numbers.",
                 {"llm": {"provider": "mock", "model": "mock"}, "tokens": {"tokenizer": "tiktoken:cl100k_base"}}),
}

SUITES: dict[str, dict] = {
    "retrieval": {
        "stage": "retrieval",
        "configs": ["bm25", "dense_bge", "dense_e5", "hybrid_rrf", "hybrid_rrf_all", "hybrid_rerank",
                    "bm25_expansion", "dense_bge_expansion", "dense_e5_expansion", "hybrid_rrf_expansion", "hybrid_rerank_expansion",
                    "hybrid_rrf_decompose", "hybrid_rerank_decompose", "hybrid_rerank_expansion_decompose", "hybrid_rerank_expansion_fallback", "hybrid_rerank_expansion_tuned"],
    },
    "ablation": {
        "stage": "retrieval",
        "configs": ["hybrid_rerank_expansion", "ablation_no_bm25", "ablation_no_dense", "ablation_no_rerank", "ablation_no_expansion"],
    },
    "agent": {"stage": "agent", "configs": ["baseline_all", "hybrid_rerank_expansion_tuned", "agent_prefetch"]},
}


def main() -> None:
    for name, (base, comment, overrides) in CONFIGS_SPEC.items():
        text = f"# {comment}\nbase: {base}.yaml\n" + yaml.safe_dump(overrides, sort_keys=False, default_flow_style=None)
        (CONFIGS / f"{name}.yaml").write_text(text, encoding="utf-8")
    (CONFIGS / "suites").mkdir(exist_ok=True)
    for name, spec in SUITES.items():
        (CONFIGS / "suites" / f"{name}.yaml").write_text(yaml.safe_dump(spec, sort_keys=False), encoding="utf-8")
    print(f"wrote {len(CONFIGS_SPEC)} configs and {len(SUITES)} suites to {CONFIGS}")


if __name__ == "__main__":
    main()
