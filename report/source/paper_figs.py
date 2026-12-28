# Column-width (3.5 in) figures for the IEEE paper. Data copied from results/REPORT.md.
import sys
import matplotlib
matplotlib.use("Agg")
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Ellipse, Rectangle, Polygon

OUT = sys.argv[1]
plt.rcParams.update({"font.family": "Times New Roman", "font.size": 7.5, "axes.linewidth": 0.6,
                     "xtick.major.width": 0.6, "ytick.major.width": 0.6, "legend.frameon": False,
                     "savefig.dpi": 300, "savefig.bbox": "tight", "savefig.pad_inches": 0.02,
                     "mathtext.fontset": "stix"})
W = 3.45

# ---------------------------------------------------------------- Fig 1: methodology / architecture
# Three swim lanes (offline indexing -> registry retrieval pipeline -> agent loop) with numbered steps.
H_ARCH = 4.95
fig = plt.figure(figsize=(W, H_ARCH))
ax = fig.add_axes([0, 0, 1, 1])
UX = 100.0
UY = UX * H_ARCH / W
ax.set_xlim(0, UX); ax.set_ylim(0, UY); ax.set_aspect("equal"); ax.axis("off")

INK = "#1f2329"
# lane palettes: (light fill, mid fill, edge/accent)
OFF = ("#eef4fa", "#d6e5f3", "#2f5f8f")
RET = ("#fdf4ea", "#f9dfc0", "#b0601e")
AGT = ("#eef7f0", "#d3ecd9", "#2f7a4b")


def gradient_lane(x, y, w, h, pal, title, subtitle, tx=2.5):
    """Rounded lane with a vertical gradient fill, a coloured title tab and a soft shadow."""
    sh = FancyBboxPatch((x + 0.7, y - 0.7), w, h, boxstyle="round,pad=0,rounding_size=2.2",
                        fc="black", ec="none", alpha=0.10, zorder=0)
    ax.add_patch(sh)
    frame = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=2.2",
                           fc="none", ec=pal[2], lw=0.8, zorder=1)
    ax.add_patch(frame)
    c0 = np.array(matplotlib.colors.to_rgb(pal[0])); c1 = np.array(matplotlib.colors.to_rgb("white"))
    t = np.linspace(0, 1, 256)[:, None, None]
    img = c0 * (1 - t) + c1 * t
    im = ax.imshow(img, extent=(x, x + w, y, y + h), origin="upper", aspect="auto", zorder=0.5,
                   interpolation="bicubic")
    im.set_clip_path(frame)
    # title tab
    tw = len(title) * 1.5 + 5
    tab = FancyBboxPatch((x + tx, y + h - 2.6), tw, 5.2, boxstyle="round,pad=0,rounding_size=1.4",
                         fc=pal[2], ec="none", zorder=4)
    ax.add_patch(tab)
    ax.text(x + tx + tw / 2, y + h, title, ha="center", va="center", color="white",
            fontsize=7, weight="bold", zorder=5)
    ax.text(x + tx + tw + 1.5, y + h - 2.9, subtitle, ha="left", va="center", color=pal[2],
            fontsize=6, style="italic", zorder=5)


def shadow_box(x, y, w, h, pal, title, lines=(), dashed=False, title_size=6.6, line_size=5.9,
               fc=None, z=3, r=1.4):
    if not dashed:
        ax.add_patch(FancyBboxPatch((x + 0.6, y - 0.6), w, h, boxstyle=f"round,pad=0,rounding_size={r}",
                                    fc="black", ec="none", alpha=0.18, zorder=z - 0.5))
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle=f"round,pad=0,rounding_size={r}",
                                fc=fc or ("white" if dashed else pal[1]), ec=pal[2],
                                lw=0.75, ls=(0, (2.5, 1.5)) if dashed else "-", zorder=z))
    n = len(lines)
    step = 2.75
    top = y + h / 2 + (n * step) / 2
    ax.text(x + w / 2, top, title, ha="center", va="center", fontsize=title_size, weight="bold",
            color=INK, zorder=z + 1)
    for i, s in enumerate(lines):
        ax.text(x + w / 2, top - (i + 1) * step, s, ha="center", va="center", fontsize=line_size,
                color=INK, zorder=z + 1)


def cylinder(x, y, w, h, pal, title, line):
    e = 2.4
    ax.add_patch(Rectangle((x + 0.6, y - 0.6 + e / 2), w, h - e, fc="black", alpha=0.16, ec="none", zorder=2.5))
    ax.add_patch(Ellipse((x + w / 2 + 0.6, y - 0.6 + e / 2), w, e, fc="black", alpha=0.16, ec="none", zorder=2.5))
    ax.add_patch(Rectangle((x, y + e / 2), w, h - e, fc=pal[1], ec="none", zorder=3))
    ax.plot([x, x], [y + e / 2, y + h - e / 2], color=pal[2], lw=0.75, zorder=3.2)
    ax.plot([x + w, x + w], [y + e / 2, y + h - e / 2], color=pal[2], lw=0.75, zorder=3.2)
    ax.add_patch(Ellipse((x + w / 2, y + e / 2), w, e, fc=pal[1], ec=pal[2], lw=0.75, zorder=2.9))
    ax.add_patch(Ellipse((x + w / 2, y + h - e / 2), w, e, fc="white", ec=pal[2], lw=0.75, zorder=3.3))
    cy = y + (h - e) / 2 + e / 4
    ax.text(x + w / 2, cy + 1.3, title, ha="center", va="center", fontsize=6.4, weight="bold", color=INK, zorder=4)
    ax.text(x + w / 2, cy - 1.5, line, ha="center", va="center", fontsize=5.8, color=INK, zorder=4)


def arrow(p, q, color=INK, lw=0.8, ls="-", cs="arc3", ms=7, z=6, style="-|>"):
    ax.add_patch(FancyArrowPatch(p, q, arrowstyle=style, mutation_scale=ms, lw=lw, color=color,
                                 ls=ls, connectionstyle=cs, zorder=z, shrinkA=0, shrinkB=0))


def badge(x, y, n, color):
    ax.add_patch(plt.Circle((x, y), 1.75, fc=color, ec="white", lw=0.6, zorder=8))
    ax.text(x, y - 0.05, str(n), ha="center", va="center", fontsize=5.8, weight="bold", color="white", zorder=9)


def label(x, y, s, color=INK, size=5.6, ha="center", style="italic", rot=0):
    ax.text(x, y, s, ha=ha, va="center", fontsize=size, color=color, style=style, rotation=rot, zorder=7,
            bbox=dict(boxstyle="round,pad=0.12", fc="white", ec="none", alpha=0.85))


# ============================================================== lanes
L1 = (3, 113, 95, 27)      # offline
L2 = (3, 55, 95, 51)       # retrieval (registry)
L3 = (3, 3, 95, 45)        # agent
gradient_lane(*L1, OFF, "OFFLINE INDEXING", "built once per corpus")
gradient_lane(*L2, RET, "REGISTRY MCP SERVER", "search_tools(q, k)")
gradient_lane(*L3, AGT, "LLM AGENT", "starts with 2 meta-tools", tx=27)

# ============================================================== lane 1: offline
# stacked corpus cards for depth
for i, dx in enumerate([2.4, 1.2]):
    ax.add_patch(FancyBboxPatch((6 + dx, 117 + dx), 27, 17, boxstyle="round,pad=0,rounding_size=1.4",
                                fc=OFF[0], ec=OFF[2], lw=0.6, zorder=2 + i * 0.1))
shadow_box(6, 117, 27, 17, OFF, "Tool corpus",
           ["500 tools · 84 servers", "66 executable", "175 registry · 259 synth."], z=3)
shadow_box(39, 118, 24, 15, OFF, "Enrichment",
           ["name + desc + params", "snake/camelCase split", "≈4 example queries"])
cylinder(70, 126, 25, 9.5, OFF, "BM25 index", "lexical tokens")
cylinder(70, 115.5, 25, 9.5, OFF, "FAISS index", r"bge 768-d · $V_t$")
arrow((33.9, 125.5), (38.6, 125.5), OFF[2])
arrow((63.3, 127.5), (69.6, 130.5), OFF[2], cs="arc3,rad=-0.15")
arrow((63.3, 123.5), (69.6, 120.0), OFF[2], cs="arc3,rad=0.15")

# ============================================================== lane 2: retrieval pipeline
# row A: query -> decompose -> rankers
ax.add_patch(FancyBboxPatch((6.6, 89.4), 13, 6.4, boxstyle="round,pad=0,rounding_size=3.2",
                            fc="black", ec="none", alpha=0.18, zorder=2.5))
ax.add_patch(FancyBboxPatch((6, 90), 13, 6.4, boxstyle="round,pad=0,rounding_size=3.2",
                            fc="white", ec=RET[2], lw=0.9, zorder=3))
ax.text(12.5, 93.2, r"query $q$", ha="center", va="center", fontsize=6.6, weight="bold", color=INK, zorder=4)

shadow_box(25, 88, 22, 10.5, RET, "Decompose", ["multi-action → sub-q."], dashed=True)
ax.text(36, 100.3, "optional", ha="center", va="center", fontsize=5.3, style="italic", color=RET[2], zorder=4)

shadow_box(60, 93, 35, 7.6, RET, "BM25 ranker", [], title_size=6.4)
shadow_box(60, 82.5, 35, 8.6, RET, "Dense ranker", [r"$\mathrm{max}_{v\in V_t}\ \cos(q,v)$"], title_size=6.4)

arrow((19.2, 93.2), (24.6, 93.2), RET[2])
arrow((47.3, 94.5), (59.6, 96.8), RET[2], cs="arc3,rad=-0.12")
arrow((47.3, 92.0), (59.6, 86.8), RET[2], cs="arc3,rad=0.12")

# indexes feed rankers (cross-lane, dashed)
arrow((90, 115.0), (90, 101.0), OFF[2], ls=(0, (2, 1.4)), lw=0.7)
arrow((76, 115.0), (76, 101.0), OFF[2], ls=(0, (2, 1.4)), lw=0.7)
label(83, 108.6, "lookup", color=OFF[2], size=5.4)

# row B (right -> left): RRF -> rerank -> gate
shadow_box(66, 61, 29, 13, RET, "RRF fusion", [r"$\Sigma_r\ 1/(k+\mathrm{rank}_r)$", r"$k=10$"])
shadow_box(36, 61, 24, 13, RET, "Cross-encoder", ["bge-reranker", "rescore top-10"])
arrow((80.5, 82.0), (80.5, 74.6), RET[2])
arrow((65.6, 67.5), (60.5, 67.5), RET[2])

# confidence gate diamond
gx, gy, gw, gh = 19.5, 67.5, 11.5, 8.2
ax.add_patch(Polygon([(gx + 0.6, gy + gh - 0.6), (gx + gw + 0.6, gy - 0.6), (gx + 0.6, gy - gh - 0.6), (gx - gw + 0.6, gy - 0.6)],
                     closed=True, fc="black", alpha=0.18, ec="none", zorder=2.5))
ax.add_patch(Polygon([(gx, gy + gh), (gx + gw, gy), (gx, gy - gh), (gx - gw, gy)],
                     closed=True, fc=RET[1], ec=RET[2], lw=0.8, zorder=3))
ax.text(gx, gy + 1.4, "confident?", ha="center", va="center", fontsize=6.0, weight="bold", color=INK, zorder=4)
ax.text(gx, gy - 1.6, r"$s_{\max}\geq\tau$", ha="center", va="center", fontsize=6.0, color=INK, zorder=4)
arrow((35.6, 67.5), (gx + gw + 0.3, gy), RET[2])

# retry loop: gate -> back into the pipeline
arrow((gx + 3.0, gy + gh - 2.6), (30.0, 87.6), RET[2], cs="arc3,rad=-0.3", ls=(0, (3, 1.5)))
ax.text(29.0, 80.2, "no: reformulate,\nretry with 2k", ha="left", va="center", fontsize=5.5, color=RET[2],
        style="italic", zorder=7, linespacing=1.05)
label(gx + 2.6, 57.4, "yes", color=RET[2], size=5.6, style="normal")

# ============================================================== lane 3: agent loop
shadow_box(6, 14, 24, 23, AGT, "LLM agent",
           ["qwen3 · Groq", "2 meta-tools", "≈580 schema", "tokens"], r=2.0)
shadow_box(38, 25, 24, 12, AGT, "load_tool(name)", ["schema → context", "tools/list_changed"], title_size=6.2)
shadow_box(70, 25, 25, 12, AGT, "Call tool", ["proxied to owning", "MCP server (sandbox)"])
shadow_box(70, 7.5, 25, 10.5, AGT, "Answer", ["final response"], fc="white")
shadow_box(38, 7.5, 24, 10.5, AGT, "Robust calling", ["repair or resample ×3"], dashed=True, title_size=6.2)

# 1: search goes up the left edge into the query
arrow((8.5, 37.4), (8.5, 89.6), AGT[2], lw=0.9, cs="arc3,rad=0")
badge(8.5, 51.5, 1, AGT[2])
label(5.6, 42.6, "search", color=AGT[2], size=5.4, rot=90)
# 2: top-k returned down to the agent
arrow((gx, gy - gh - 0.3), (gx, 37.4), RET[2], lw=0.9)
badge(gx, 51.5, 2, RET[2])
label(gx + 2.9, 42.6, "top-k", color=RET[2], size=5.4, rot=90)
# 3: load, 4: call, 5: answer
arrow((30.3, 31.0), (37.6, 31.0), AGT[2], lw=0.9); badge(34.0, 34.4, 3, AGT[2])
arrow((62.3, 31.0), (69.6, 31.0), AGT[2], lw=0.9); badge(66.0, 34.4, 4, AGT[2])
arrow((82.5, 24.6), (82.5, 18.4), AGT[2], lw=0.9); badge(86.2, 21.5, 5, AGT[2])
# tool result / error feeds back to the agent
arrow((74, 24.6), (30.3, 21.0), AGT[2], lw=0.7, ls=(0, (2.5, 1.5)), cs="arc3,rad=-0.12")
label(50.5, 21.0, "result / error → widen search", color=AGT[2], size=5.3)
# robust calling wraps provider calls
arrow((37.6, 12.8), (30.3, 17.5), AGT[2], lw=0.7, ls=(0, (2, 1.4)), style="<|-|>")

fig.savefig(f"{OUT}/p_arch.png"); plt.close(fig)

# ---------------------------------------------------------------- Fig 2: Recall@5 vs N
N = [10, 50, 100, 200, 500]
series = [
    ("BM25", [0.722, 0.698, 0.661, 0.601, 0.490], "o", ":"),
    ("Dense (bge)", [0.984, 0.907, 0.819, 0.754, 0.688], "s", "--"),
    ("Hybrid RRF", [0.984, 0.925, 0.841, 0.748, 0.669], "^", "-."),
    ("Hybrid + rerank", [0.964, 0.925, 0.865, 0.841, 0.722], "v", (0, (5, 1, 1, 1))),
    ("Full pipeline (+ expansion)", [0.964, 0.913, 0.889, 0.823, 0.752], "D", "-"),
]
fig, ax = plt.subplots(figsize=(W, 2.1))
for name, ys, m, ls in series:
    ax.plot(N, ys, marker=m, ls=ls, lw=0.9 if name.startswith("Full") else 0.7, ms=3, color="black" if name.startswith("Full") else "0.35", label=name)
ax.set_xscale("log"); ax.set_xticks(N); ax.set_xticklabels([str(n) for n in N]); ax.minorticks_off()
ax.set_xlabel("Number of tools in the collection (log scale)"); ax.set_ylabel("Recall@5 (test split)")
ax.set_ylim(0.45, 1.01); ax.grid(alpha=0.3, lw=0.4); ax.legend(fontsize=6.5, loc="lower left", ncol=1)
fig.savefig(f"{OUT}/p_recall.png"); plt.close(fig)

# ---------------------------------------------------------------- Fig 3: tokens
base = [905, 4631, 9218, 18263, 46490]; ret = [575, 584, 585, 584, 581]
fig, ax = plt.subplots(figsize=(W, 1.95))
ax.plot(N, base, "o-", color="black", lw=0.9, ms=3, label="Baseline (all schemas in prompt)")
ax.plot(N, ret, "s--", color="0.4", lw=0.9, ms=3, label="Retrieval agent (ours)")
ax.axvline(128, color="0.5", lw=0.6, ls=":")
ax.text(136, 1500, "128-tool API limit", fontsize=6.5, color="0.3", rotation=90, va="bottom")
for x, y in [(500, 46490), (500, 581)]:
    ax.annotate(f"{y:,}", (x, y), textcoords="offset points", xytext=(-4, 4), ha="right", fontsize=6.5)
ax.set_xscale("log"); ax.set_yscale("log"); ax.set_xticks(N); ax.set_xticklabels([str(n) for n in N]); ax.minorticks_off()
ax.set_xlabel("Number of tools (log scale)"); ax.set_ylabel("Tool-schema tokens per prompt")
ax.set_ylim(400, 1.2e5); ax.grid(alpha=0.3, lw=0.4); ax.legend(fontsize=6.5, loc="upper left")
fig.savefig(f"{OUT}/p_tokens.png"); plt.close(fig)

# ---------------------------------------------------------------- Fig 4: rerank depth
lab = ["none", "10", "20", "30", "50"]; rec = [0.756, 0.841, 0.817, 0.752, 0.740]; p50 = [1.5, 24.8, 26.4, 25.5, 41.5]
fig, ax = plt.subplots(figsize=(W, 1.85))
xs = range(len(lab))
bars = ax.bar(xs, rec, width=0.55, color="0.8", edgecolor="black", lw=0.6, label="Recall@5")
for x, r in zip(xs, rec): ax.text(x, r + 0.004, f"{r:.3f}", ha="center", fontsize=6.5)
ax.set_ylim(0.70, 0.87); ax.set_xticks(list(xs)); ax.set_xticklabels(lab)
ax.set_xlabel("Reranking depth (top-n fused candidates rescored)"); ax.set_ylabel("Recall@5 at 500 tools")
ax2 = ax.twinx(); ax2.plot(list(xs), p50, "ko--", ms=3, lw=0.8, label="p50 latency"); ax2.set_ylabel("p50 latency (ms)"); ax2.set_ylim(0, 50)
h1, l1 = ax.get_legend_handles_labels(); h2, l2 = ax2.get_legend_handles_labels()
ax.legend(h1 + h2, l1 + l2, fontsize=6.5, loc="upper left")
fig.savefig(f"{OUT}/p_rerank.png"); plt.close(fig)
print("ok")
