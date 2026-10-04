"""Figures for the report (matplotlib, static PNG + SVG).

Styling follows one system: a fixed categorical order where each configuration always
gets the same colour (colour follows the entity, never its rank), 2px lines, 8px
markers, a hairline grid, one y-axis per panel (tokens and accuracy are separate
panels, never a dual axis), and a legend plus direct end-labels when <= 4 series.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

SLOTS = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#4a3aa7", "#e34948"]
INK, INK2, MUTED, GRID, AXIS, SURFACE = "#0b0b0b", "#52514e", "#898781", "#e1e0d9", "#c3c2b7", "#fcfcfb"

# Fixed entity -> slot mapping, so a config has the same colour in every figure.
ENTITY_COLOR = {
    "hybrid_rerank_expansion": SLOTS[0], "baseline_all": SLOTS[1], "bm25": SLOTS[2], "dense_bge": SLOTS[3],
    "dense_e5": SLOTS[4], "hybrid_rrf": SLOTS[5], "hybrid_rerank": SLOTS[6], "agent_prefetch": SLOTS[7], "hybrid_rerank_expansion_tuned": SLOTS[0],
    "retrieval": SLOTS[0], "baseline": SLOTS[1],
}
LABELS = {
    "hybrid_rerank_expansion": "Hybrid + rerank + expansion", "baseline_all": "Baseline (all tools)", "bm25": "BM25",
    "dense_bge": "Dense (bge)", "dense_e5": "Dense (e5)", "hybrid_rrf": "Hybrid RRF", "hybrid_rerank": "Hybrid + rerank",
    "agent_prefetch": "Retrieval agent (prefetch)", "hybrid_rerank_expansion_tuned": "Retrieval agent (tuned hybrid)", "retrieval": "Retrieval agent", "baseline": "Baseline (all tools)",
}


def _color(name: str, i: int) -> str:
    return ENTITY_COLOR.get(name, SLOTS[i % len(SLOTS)])


def _style(ax, title: str, xlabel: str, ylabel: str) -> None:
    ax.set_facecolor(SURFACE)
    ax.set_title(title, loc="left", fontsize=11, color=INK, pad=10)
    ax.set_xlabel(xlabel, color=INK2, fontsize=9)
    ax.set_ylabel(ylabel, color=INK2, fontsize=9)
    ax.grid(True, axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(AXIS)
    ax.tick_params(colors=MUTED, labelsize=8, length=0)


def _figure(ncols: int = 1, width: float = 6.4):
    fig, axes = plt.subplots(1, ncols, figsize=(width * ncols, 4.0), facecolor=SURFACE)
    return fig, (axes if ncols > 1 else [axes])


def _save(fig, out: Path) -> Path:
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(out.with_suffix(".png"), dpi=160, facecolor=SURFACE)
    fig.savefig(out.with_suffix(".svg"), facecolor=SURFACE)
    plt.close(fig)
    return out.with_suffix(".png")


def line_panel(ax, df: pd.DataFrame, x: str, y: str, series: str, order: list[str] | None = None) -> None:
    names = order or list(dict.fromkeys(df[series]))
    names = [n for n in names if n in set(df[series])]
    for i, name in enumerate(names):
        d = df[df[series] == name].sort_values(x)
        c = _color(name, i)
        ax.plot(d[x], d[y], color=c, linewidth=2, marker="o", markersize=8, markeredgecolor=SURFACE, markeredgewidth=2,
                label=LABELS.get(name, name))
        if len(names) <= 4 and len(d):
            ax.annotate(f"{d[y].iloc[-1]:.2f}" if d[y].iloc[-1] < 10 else f"{d[y].iloc[-1]:,.0f}",
                        (d[x].iloc[-1], d[y].iloc[-1]), textcoords="offset points", xytext=(8, 0), va="center",
                        fontsize=8, color=INK2)
    ax.set_xscale("log")
    ticks = sorted(df[x].unique())
    ax.set_xticks(ticks)
    ax.set_xticklabels([str(t) for t in ticks])
    ax.minorticks_off()
    if len(names) >= 2:
        ax.legend(frameon=False, fontsize=8, labelcolor=INK2)


def scaling_retrieval(summary: pd.DataFrame, out: Path, metric: str = "recall_at_5") -> Path:
    fig, (ax,) = _figure()
    order = ["bm25", "dense_bge", "dense_e5", "hybrid_rrf", "hybrid_rerank", "hybrid_rerank_expansion_tuned"]
    line_panel(ax, summary[summary["config_name"].isin(order)], "tool_count", metric, "config_name", order)
    _style(ax, f"Retrieval {metric.replace('_at_', '@').replace('_', ' ')} as the toolset grows", "Tools in corpus (log scale)", metric.replace("_at_", "@"))
    ax.set_ylim(0, 1.02)
    return _save(fig, out)


def scaling_agent(summary: pd.DataFrame, out: Path) -> Path:
    fig, (a1, a2) = _figure(2, 5.2)
    line_panel(a1, summary, "tool_count", "tool_accuracy", "config_name")
    _style(a1, "Tool-selection accuracy", "Tools available (log scale)", "Tool accuracy")
    a1.set_ylim(0, 1.02)
    line_panel(a2, summary, "tool_count", "prompt_tokens_per_query", "config_name")
    _style(a2, "Prompt tokens per query", "Tools available (log scale)", "Tokens")
    a2.set_ylim(bottom=0)
    return _save(fig, out)


def token_scaling(tok: pd.DataFrame, out: Path) -> Path:
    long = pd.concat([
        tok[["tool_count", "baseline_prompt_tokens"]].rename(columns={"baseline_prompt_tokens": "tokens"}).assign(series="baseline"),
        tok[["tool_count", "retrieval_prompt_tokens"]].rename(columns={"retrieval_prompt_tokens": "tokens"}).assign(series="retrieval"),
    ])
    fig, (ax,) = _figure()
    line_panel(ax, long, "tool_count", "tokens", "series", ["baseline", "retrieval"])
    _style(ax, "Tool-context prompt size (no LLM needed)", "Tools available (log scale)", "Prompt tokens")
    ax.set_yscale("log")
    return _save(fig, out)


def rerank_tradeoff(df: pd.DataFrame, out: Path) -> Path:
    """df: top_n, latency_p50_ms, recall_at_5 (one point per rerank depth)."""
    fig, (ax,) = _figure()
    d = df.sort_values("latency_p50_ms")
    ax.plot(d["latency_p50_ms"], d["recall_at_5"], color=SLOTS[0], linewidth=2, marker="o", markersize=8,
            markeredgecolor=SURFACE, markeredgewidth=2)
    for _, r in d.iterrows():
        label = "no rerank" if r["top_n"] == 0 else f"top-{int(r['top_n'])}"
        ax.annotate(label, (r["latency_p50_ms"], r["recall_at_5"]), textcoords="offset points", xytext=(6, -12), fontsize=8, color=INK2)
    _style(ax, "Reranking depth: latency vs Recall@5 (500 tools)", "Median search latency (ms)", "Recall@5")
    return _save(fig, out)


def grouped_bars(df: pd.DataFrame, category: str, series: list[str], out: Path, title: str, ylabel: str) -> Path:
    """Bars for a few series per category (e.g. Recall@5 by query type, with vs without expansion)."""
    fig, (ax,) = _figure()
    cats = list(df[category])
    width = 0.8 / len(series)
    for i, s in enumerate(series):
        xs = [j + (i - (len(series) - 1) / 2) * (width + 0.02) for j in range(len(cats))]
        bars = ax.bar(xs, df[s], width=width, color=_color(s, i), label=LABELS.get(s, s), edgecolor=SURFACE, linewidth=2)
        for b, v in zip(bars, df[s]):
            ax.annotate(f"{v:.2f}", (b.get_x() + b.get_width() / 2, v), textcoords="offset points", xytext=(0, 3), ha="center", fontsize=8, color=INK2)
    ax.set_xticks(range(len(cats)))
    ax.set_xticklabels(cats)
    ax.set_ylim(0, 1.1)
    ax.legend(frameon=False, fontsize=8, labelcolor=INK2)
    _style(ax, title, "", ylabel)
    return _save(fig, out)
