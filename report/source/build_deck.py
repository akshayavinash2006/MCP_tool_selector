import copy, re, sys
from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION, XL_LABEL_POSITION, XL_TICK_LABEL_POSITION
from pptx.oxml.ns import qn
from lxml import etree

REF, OUT, ROOT, SP = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
FONT = "Bookman Old Style"
RED = RGBColor(0xC0, 0x00, 0x00)
NAVY = RGBColor(0x00, 0x20, 0x60)
BLACK = RGBColor(0, 0, 0)
GREY = RGBColor(0x59, 0x59, 0x59)
LIGHT = RGBColor(0xDE, 0xE5, 0xF2)
GREEN = RGBColor(0x1E, 0x7B, 0x34)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
SERIES = [RGBColor(0xA6, 0xA6, 0xA6), RGBColor(0x00, 0x20, 0x60), RGBColor(0xC0, 0x00, 0x00),
          RGBColor(0x2E, 0x75, 0xB6), RGBColor(0xED, 0x7D, 0x31)]

prs = Presentation(REF)
slides = list(prs.slides)
TITLE_TPL = copy.deepcopy([s for s in slides[2].shapes if s.name == "Google Shape;143;p5"][0]._element)
SLDNUM_TPL = copy.deepcopy([s for s in slides[2].shapes if s.is_placeholder and s.placeholder_format.idx == 12][0]._element)

# drop every slide except the title slide
sldIdLst = prs.slides._sldIdLst
for sldId in list(sldIdLst)[1:]:
    prs.part.drop_rel(sldId.rId)
    sldIdLst.remove(sldId)

LAYOUT = prs.slide_layouts[0]

# ---------------------------------------------------------------- helpers
def runs_from(text):
    """'**bold** plain' -> [(text, bold)]"""
    out = []
    for i, part in enumerate(re.split(r"\*\*", text)):
        if part:
            out.append((part, i % 2 == 1))
    return out

def style_run(r, size, bold=False, color=BLACK, italic=False):
    f = r.font
    f.name = FONT; f.size = Pt(size); f.bold = bold; f.italic = italic
    f.color.rgb = color
    rPr = r._r.get_or_add_rPr()
    for tag in ("a:ea", "a:cs"):
        el = rPr.find(qn(tag))
        if el is None:
            el = etree.SubElement(rPr, qn(tag))
        el.set("typeface", FONT)

def set_bullet(p, kind, level=0, size=16):
    pPr = p._p.get_or_add_pPr()
    for tag in ("a:buNone", "a:buChar", "a:buAutoNum", "a:buFont"):
        for el in pPr.findall(qn(tag)):
            pPr.remove(el)
    if kind is None:
        pPr.set("marL", str(int(Inches(0.0 + 0.35 * level))))
        pPr.set("indent", "0")
        etree.SubElement(pPr, qn("a:buNone"))
        return
    marL = Inches(0.4 + 0.4 * level)
    pPr.set("marL", str(int(marL)))
    pPr.set("indent", str(-int(Inches(0.32))))
    if kind == "num":
        bf = etree.SubElement(pPr, qn("a:buFont")); bf.set("typeface", "+mj-lt")
        an = etree.SubElement(pPr, qn("a:buAutoNum")); an.set("type", "arabicPeriod")
    else:
        bf = etree.SubElement(pPr, qn("a:buFont")); bf.set("typeface", "Arial")
        bc = etree.SubElement(pPr, qn("a:buChar")); bc.set("char", "•" if kind == "dot" else "○")

def textbox(slide, x, y, w, h, items, size=16, anchor=MSO_ANCHOR.TOP, color=BLACK, align=PP_ALIGN.LEFT,
            space_after=6, name=None):
    """items: list of str or (kind, level, str) where kind in None|'num'|'dot'|'sub'."""
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    if name: tb.name = name
    tf = tb.text_frame; tf.word_wrap = True; tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = Inches(0.05)
    first = True
    for it in items:
        if isinstance(it, str):
            it = (None, 0, it)
        kind, level, text = it[:3]
        psize = it[3] if len(it) > 3 else size
        p = tf.paragraphs[0] if first else tf.add_paragraph()
        first = False
        p.alignment = align
        p.space_after = Pt(space_after)
        set_bullet(p, kind, level, psize)
        for t, b in runs_from(text):
            r = p.add_run(); r.text = t
            style_run(r, psize, bold=b, color=color)
    return tb

def new_slide(title, subtitle=None):
    s = prs.slides.add_slide(LAYOUT)
    for ph in list(s.placeholders):
        ph._element.getparent().remove(ph._element)
    tree = s.shapes._spTree
    t = copy.deepcopy(TITLE_TPL)
    t.find(".//" + qn("a:t")).text = title
    tree.append(t)
    tree.append(copy.deepcopy(SLDNUM_TPL))
    if subtitle:
        textbox(s, 0.45, 1.02, 12.45, 0.5, [subtitle], size=20, color=NAVY, align=PP_ALIGN.CENTER,
                space_after=0, name="Subtitle")
    return s

def stat(slide, x, y, w, h, big, label, big_size=36, label_size=14, fill=NAVY):
    box = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    box.adjustments[0] = 0.12
    box.fill.solid(); box.fill.fore_color.rgb = fill
    box.line.fill.background()
    box.shadow.inherit = False
    tf = box.text_frame; tf.word_wrap = True; tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    tf.margin_left = tf.margin_right = Inches(0.12)
    p = tf.paragraphs[0]; p.alignment = PP_ALIGN.CENTER
    r = p.add_run(); r.text = big; style_run(r, big_size, bold=True, color=WHITE)
    p2 = tf.add_paragraph(); p2.alignment = PP_ALIGN.CENTER
    r2 = p2.add_run(); r2.text = label; style_run(r2, label_size, color=WHITE)
    return box

def table(slide, x, y, w, rows, col_w=None, size=14, row_h=0.42, bold_rows=(), first_col_left=True,
          cell_colors=None):
    nr, nc = len(rows), len(rows[0])
    gs = slide.shapes.add_table(nr, nc, Inches(x), Inches(y), Inches(w), Inches(row_h * nr))
    tbl = gs.table
    # plain style: no banding, thin black borders (matches the template)
    tblPr = tbl._tbl.tblPr
    tblPr.set("firstRow", "0"); tblPr.set("bandRow", "0")
    if col_w:
        tot = sum(col_w)
        for i, cw in enumerate(col_w):
            tbl.columns[i].width = Emu(int(Inches(w) * cw / tot))
    for ri in range(nr):
        tbl.rows[ri].height = Inches(row_h)
        for ci in range(nc):
            cell = tbl.cell(ri, ci)
            cell.margin_left = cell.margin_right = Inches(0.06)
            cell.margin_top = cell.margin_bottom = Inches(0.03)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.fill.solid()
            cell.fill.fore_color.rgb = LIGHT if ri == 0 else WHITE
            tf = cell.text_frame; tf.word_wrap = True
            p = tf.paragraphs[0]
            p.alignment = PP_ALIGN.LEFT if (ci == 0 and first_col_left and ri > 0) else PP_ALIGN.CENTER
            txt = str(rows[ri][ci])
            color = BLACK
            if cell_colors and (ri, ci) in cell_colors:
                color = cell_colors[(ri, ci)]
            for t, b in runs_from(txt):
                r = p.add_run(); r.text = t
                style_run(r, size, bold=b or ri == 0 or ri in bold_rows, color=color)
            tcPr = cell._tc.get_or_add_tcPr()
            for side in ("a:lnL", "a:lnR", "a:lnT", "a:lnB"):
                ln = etree.SubElement(tcPr, qn(side)); ln.set("w", "9525")
                sf = etree.SubElement(ln, qn("a:solidFill"))
                c = etree.SubElement(sf, qn("a:srgbClr")); c.set("val", "000000")
            # schema order: borders must precede the fill
            fill = tcPr.find(qn("a:solidFill"))
            if fill is not None:
                tcPr.remove(fill); tcPr.append(fill)
    return gs

def style_chart(chart, legend=True, size=12, title=None):
    chart.font.name = FONT
    chart.font.size = Pt(size)
    chart.has_legend = legend
    if legend:
        chart.legend.position = XL_LEGEND_POSITION.BOTTOM
        chart.legend.include_in_layout = False
        chart.legend.font.size = Pt(size)
        chart.legend.font.name = FONT
    if title:
        chart.has_title = True
        chart.chart_title.text_frame.text = title
        for p in chart.chart_title.text_frame.paragraphs:
            for r in p.runs:
                style_run(r, size + 2, bold=True, color=BLACK)
    else:
        chart.has_title = False

def quiet_axes(chart, val_title=None, cat_title=None, val_fmt=None, vmin=None, vmax=None, size=12):
    va, ca = chart.value_axis, chart.category_axis
    va.has_major_gridlines = True
    va.major_gridlines.format.line.color.rgb = RGBColor(0xD9, 0xD9, 0xD9)
    va.format.line.fill.background()
    ca.format.line.color.rgb = RGBColor(0x80, 0x80, 0x80)
    for ax in (va, ca):
        ax.tick_labels.font.size = Pt(size); ax.tick_labels.font.name = FONT
        ax.tick_labels.font.color.rgb = GREY
    if val_fmt:
        va.tick_labels.number_format = val_fmt; va.tick_labels.number_format_is_linked = False
    if vmin is not None: va.minimum_scale = vmin
    if vmax is not None: va.maximum_scale = vmax
    for ax, t in ((va, val_title), (ca, cat_title)):
        if t:
            ax.has_title = True
            ax.axis_title.text_frame.text = t
            for r in ax.axis_title.text_frame.paragraphs[0].runs:
                style_run(r, size, color=GREY)

def color_series(chart, colors, line=False, width=2.5):
    for s, c in zip(chart.plots[0].series, colors):
        if line:
            s.format.line.color.rgb = c; s.format.line.width = Pt(width)
            s.smooth = False
            s.marker.style = 8  # circle
            s.marker.size = 7
            s.marker.format.fill.solid(); s.marker.format.fill.fore_color.rgb = c
            s.marker.format.line.color.rgb = c
        else:
            s.format.fill.solid(); s.format.fill.fore_color.rgb = c

def labels(plot_or_series, fmt="0.000", size=11, pos=XL_LABEL_POSITION.OUTSIDE_END, color=BLACK):
    plot_or_series.has_data_labels = True if hasattr(plot_or_series, "has_data_labels") else None
    dl = plot_or_series.data_labels
    dl.number_format = fmt; dl.number_format_is_linked = False
    dl.font.size = Pt(size); dl.font.name = FONT; dl.font.color.rgb = color
    dl.position = pos
    dl.show_value = True

def notes(slide, text):
    slide.notes_slide.notes_text_frame.text = text

FIG = ROOT + "/results/figures"
# ================================================================ slide 1 (title)
s1 = prs.slides[0]
for sh in s1.shapes:
    if sh.name == "Google Shape;127;p1":
        tf = sh.text_frame
        p = tf.paragraphs[0]
        for r in p.runs[1:]:
            r._r.getparent().remove(r._r)
        p.runs[0].text = "Scalable Tool Retrieval for LLM Agents using MCP"
        for extra in tf.paragraphs[1:]:
            extra._p.getparent().remove(extra._p)
    if sh.name == "Google Shape;128;p1":
        tf = sh.text_frame
        p = tf.paragraphs[0]
        base = copy.deepcopy(p.runs[0]._r.get_or_add_rPr())
        for r in p.runs[1:]:
            r._r.getparent().remove(r._r)
        p.runs[0].text = "Aditya Sridhar (1RV24CS018)  ·  Akshay Avinash (1RV24CS027)"
        p.runs[0].font.size = Pt(20)
        p2 = copy.deepcopy(p._p)
        p._p.addnext(p2)
        tf.paragraphs[1].runs[0].text = "Mentor: Dr. Chethana R. Murthy  ·  Experiential Learning, CSE"
        tf.paragraphs[1].runs[0].font.size = Pt(16)
        tf.paragraphs[1].runs[0].font.bold = False

# ================================================================ outline
s = new_slide("EL Phase-II\nPresentation Outline")
s.shapes[-2 if False else 0]  # noop
# make the two-line title fit like the template
for sh in s.shapes:
    if sh.name == "Google Shape;143;p5":
        sh.top = Inches(0.12); sh.height = Inches(1.35)
        p = sh.text_frame.paragraphs[0]
        r = p.runs[0]; r.text = "EL Phase-II"
        np_ = copy.deepcopy(p._p); p._p.addnext(np_)
        sh.text_frame.paragraphs[1].runs[0].text = "Presentation Outline"
items = ["Introduction & Problem", "Objectives & Success Targets", "Methodology", "Experimental Setup",
         "Results", "Discussion", "Conclusion & Future Scope"]
textbox(s, 0.7, 1.75, 6.5, 4.9, [("dot", 0, t) for t in items], size=26, color=RGBColor(0xFF, 0, 0),
        space_after=10, name="Outline")
textbox(s, 7.9, 1.85, 4.6, 0.5, ["**Results at a glance (500 tools)**"], size=16, name="GlanceHead")
stat(s, 7.9, 2.4, 4.6, 1.15, "98.4%", "fewer tool-schema tokens than the all-tools baseline")
stat(s, 7.9, 3.75, 4.6, 1.15, "4 / 4", "correct tool where the baseline is rejected (>128 tools)")
stat(s, 7.9, 5.1, 4.6, 1.15, "0.770", "best Recall@5 (0.841 with top-10 reranking)")

# ================================================================ introduction
s = new_slide("Introduction")
textbox(s, 0.45, 1.15, 7.6, 5.6, [
    "**Why it matters:** LLM agents act through tools, and the **Model Context Protocol (MCP)** makes it easy to connect hundreds of them. The usual approach puts **every tool schema in every prompt**.",
    "**Three bottlenecks of the all-tools approach:**",
    ("num", 0, "**Context cost:** ~93 tokens per schema, so 500 tools add ~46,000 tokens before the question is read."),
    ("num", 0, "**Hard limits:** OpenAI-compatible APIs (incl. Groq) accept at most **128 tools** per request."),
    ("num", 0, "**Confusion:** look-alike tools (send_email vs send_email_draft) are easy to mix up."),
    "**Our idea:** treat tool selection as **retrieval**. The agent starts with two meta-tools, **search_tools** and **load_tool**, and loads only what it needs.",
], size=16, space_after=10, name="IntroText")
stat(s, 8.5, 1.3, 4.3, 1.55, "46,490", "prompt tokens of tool schemas at 500 tools", big_size=36)
stat(s, 8.5, 3.1, 4.3, 1.55, "128", "max tools per request on the provider", big_size=36)
stat(s, 8.5, 4.9, 4.3, 1.55, "37", "hand-labelled confusable tool pairs", big_size=36)

# ================================================================ objectives
s = new_slide("Objectives & Success Targets")
textbox(s, 0.45, 1.2, 5.6, 5.5, [
    ("num", 0, "Build a realistic **500-tool corpus** (66 executable, 434 distractors) with **120 labelled queries**."),
    ("num", 0, "Design a **hybrid retrieval pipeline**: BM25 + dense + RRF + cross-encoder + query expansion."),
    ("num", 0, "Expose it through a standard **Registry MCP server** (search_tools, load_tool, proxying)."),
    ("num", 0, "Compare a **dynamic agent** with an **all-tools baseline** under identical conditions."),
    ("num", 0, "Provide a reproducible **evaluation harness** and a side-by-side **web app**."),
], size=16, space_after=12, name="Objectives")
table(s, 6.4, 1.35, 6.5, [
    ["Measurable target", "Goal"],
    ["Recall@5 at 500 tools", "≥ 0.85"],
    ["Prompt-token reduction at 500 tools", "≥ 80%"],
    ["search_tools p95, no rerank", "< 100 ms"],
    ["search_tools p95, with rerank", "< 500 ms"],
    ["Retrieval tool context vs 10 tools", "within ±20%"],
], col_w=[4.2, 2.3], size=15, row_h=0.62)

# ================================================================ methodology: architecture
s = new_slide("System Architecture")
s.shapes.add_picture(SP + "/docx/word/media/image5.png", Inches(0.45), Inches(1.2), height=Inches(5.55))
textbox(s, 8.35, 1.2, 4.55, 5.6, [
    "**How a request flows:**",
    ("num", 0, "**Start:** the agent sees only search_tools and load_tool."),
    ("num", 0, "**Search** with a plain-language need, e.g. \"current weather in a city\"."),
    ("num", 0, "**Rank:** the registry returns the top-k tools with scores."),
    ("num", 0, "**Load:** load_tool adds the schema and emits tools/list_changed."),
    ("num", 0, "**Call:** proxied to the owning MCP server in a sandbox."),
    "**Baseline:** all N schemas in the prompt, same model, servers and sandbox.",
], size=15, space_after=8, name="FlowText")

# ================================================================ methodology: retrieval pipeline
s = new_slide("Retrieval Pipeline")
textbox(s, 0.45, 1.2, 8.0, 5.6, [
    ("num", 0, "**Enrichment:** each tool = name + description + parameter names, plus **3-5 synthetic example queries** (expansion)."),
    ("num", 0, "**BM25** keyword search with snake_case / camelCase splitting (get_tasks_due ↔ \"tasks due\")."),
    ("num", 0, "**Dense search:** bge-base / e5-base 768-d embeddings in FAISS; score = max over a tool's vectors."),
    ("num", 0, "**Reciprocal Rank Fusion:** Σ 1/(k + rank), k = 10."),
    ("num", 0, "**Cross-encoder rerank** (bge-reranker-base) of the top fused candidates."),
    ("num", 0, "**Fallback:** if confidence < τ (tuned on dev), reformulate and retry with 2k results."),
    ("num", 0, "**Decomposition** (optional) for multi-action requests."),
    "All tuning on the **36-query dev split**; the **84-query test split** is used only for reporting.",
], size=15, space_after=8, name="PipelineText")
s.shapes.add_picture(ROOT + "/report/source/img/p_arch.png", Inches(8.85), Inches(1.15), height=Inches(5.65))

# ================================================================ experimental setup
s = new_slide("Experimental Setup")
table(s, 0.45, 1.25, 6.9, [
    ["Item", "Setting"],
    ["Tool corpus", "500 tools on 84 servers"],
    ["Executable tools", "66 on 9 sandboxed MCP servers"],
    ["Labelled queries", "120: 72 single, 30 multi, 18 ambiguous"],
    ["Splits", "dev 36 (tuning) / test 84 (reported)"],
    ["Tool counts", "10, 50, 100, 200, 500 (nested sets)"],
    ["Agent LLM", "qwen3.8-27b on Groq, temperature 0"],
    ["Hardware", "Laptop, 8 GB NVIDIA GPU (CPU + CUDA)"],
], col_w=[2.2, 4.7], size=14, row_h=0.6)
cd = CategoryChartData()
cd.categories = ["Custom FastMCP", "Open-source ports", "Registry defs", "Synthetic distractors"]
cd.add_series("Tools", (27, 39, 175, 259))
gf = s.shapes.add_chart(XL_CHART_TYPE.DOUGHNUT, Inches(7.7), Inches(1.15), Inches(5.2), Inches(5.6), cd)
ch = gf.chart
style_chart(ch, legend=True, size=12, title="500-tool corpus composition")
pl = ch.plots[0]
for i, c in enumerate([RGBColor(0xC0, 0, 0), RGBColor(0xED, 0x7D, 0x31), NAVY, RGBColor(0xA6, 0xA6, 0xA6)]):
    pt = pl.series[0].points[i]
    pt.format.fill.solid(); pt.format.fill.fore_color.rgb = c
pl.has_data_labels = True
pl.data_labels.number_format = "0"; pl.data_labels.number_format_is_linked = False
pl.data_labels.font.size = Pt(13); pl.data_labels.font.bold = True; pl.data_labels.font.color.rgb = WHITE
pl.data_labels.font.name = FONT
pl.data_labels.show_value = True

# ================================================================ RESULTS: scorecard
s = new_slide("Results", "Six of nine success targets met")
G, R_ = GREEN, RED
rows = [
    ["Target", "Measured", "Met"],
    ["Prompt-token reduction at 500 tools ≥ 80%", "**98.4%**", "Yes"],
    ["Retrieval tool context within ±20% of 10-tool size", "**+1.0%**", "Yes"],
    ["Query expansion improves Recall@5", "+0.022 to +0.169", "Yes"],
    ["search_tools p95 < 100 ms (hybrid RRF, CPU)", "64.1 ms", "Yes"],
    ["search_tools p95 < 100 ms (hybrid RRF, GPU)", "19.9 ms", "Yes"],
    ["search_tools p95 < 500 ms (with rerank, GPU)", "82.1 ms", "Yes"],
    ["search_tools p95 < 500 ms (with rerank, CPU)", "1,448.7 ms", "No"],
    ["Hybrid RRF beats best single retriever", "0.669 vs 0.688", "No"],
    ["Best Recall@5 at 500 tools ≥ 0.85", "0.770", "No"],
]
cc = {}
for i in range(1, len(rows)):
    cc[(i, 2)] = G if rows[i][2] == "Yes" else R_
    rows[i][2] = "**" + rows[i][2] + "**"
table(s, 0.9, 1.65, 11.55, rows, col_w=[6.6, 3.0, 1.2], size=15, row_h=0.5, cell_colors=cc)
notes(s, "Scorecard from results/tables/targets.csv. Token and latency targets met; retrieval accuracy at 500 tools is the main gap.")

# ================================================================ RESULTS: tokens
s = new_slide("Results", "Baseline grows with every tool; the retrieval agent stays at ~580 tokens")
cd = CategoryChartData()
cd.categories = ["10", "50", "100", "200", "500"]
cd.add_series("All-tools baseline", (905, 4631, 9218, 18263, 46490))
cd.add_series("Retrieval agent", (575, 584, 585, 584, 581))
gf = s.shapes.add_chart(XL_CHART_TYPE.LINE_MARKERS, Inches(0.45), Inches(1.6), Inches(7.6), Inches(5.15), cd)
ch = gf.chart
style_chart(ch, legend=True, title="Tool-schema tokens per prompt")
quiet_axes(ch, val_title="Tokens", cat_title="Number of tools (N, not to scale)", val_fmt="#,##0")
color_series(ch, [RED, NAVY], line=True)
for sr in ch.plots[0].series:
    sr.data_labels.show_value = True
    sr.data_labels.number_format = "#,##0"; sr.data_labels.number_format_is_linked = False
    sr.data_labels.font.size = Pt(11); sr.data_labels.font.name = FONT
    sr.data_labels.position = XL_LABEL_POSITION.ABOVE
r_s = ch.plots[0].series[1]
r_s.data_labels.show_value = False
lp = r_s.points[4].data_label
lp.has_text_frame = True; lp.text_frame.text = "581"; lp.position = XL_LABEL_POSITION.ABOVE
for r in lp.text_frame.paragraphs[0].runs: style_run(r, 11, bold=True, color=NAVY)
stat(s, 8.45, 1.7, 4.45, 1.45, "98.4%", "fewer tool tokens at 500 tools (46,490 → 581)")
stat(s, 8.45, 3.35, 4.45, 1.45, "+1.0%", "change in retrieval context from 10 to 500 tools (target ±20%)")
textbox(s, 8.45, 5.0, 4.45, 1.75, [
    "Measured with the LLM tokenizer. Even at **50 tools** the reduction is already **84.5%**.",
], size=14, name="TokNote")

# ================================================================ RESULTS: end-to-end agents
s = new_slide("Results", "End-to-end agents: the retrieval agent keeps working past the 128-tool limit")
table(s, 0.45, 1.65, 7.4, [
    ["Tools (N)", "Baseline accuracy", "Baseline tokens", "Retrieval accuracy", "Retrieval tokens"],
    ["10", "4 / 4", "2,592", "4 / 4", "3,991"],
    ["50", "4 / 4", "10,059", "4 / 4", "4,049"],
    ["500", "0 / 4 (rejected)", "—", "**4 / 4**", "**4,073**"],
], col_w=[1.1, 1.7, 1.5, 1.6, 1.5], size=14, row_h=0.62, cell_colors={(3, 1): RED})
cd = CategoryChartData()
cd.categories = ["10 tools", "50 tools", "500 tools"]
cd.add_series("Baseline", (2592, 10059, None))
cd.add_series("Retrieval agent", (3991, 4049, 4073))
gf = s.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(8.2), Inches(1.55), Inches(4.7), Inches(5.2), cd)
ch = gf.chart
style_chart(ch, legend=True, title="Prompt tokens per query")
quiet_axes(ch, val_fmt="#,##0", vmin=0)
color_series(ch, [RED, NAVY])
labels(ch.plots[0], fmt="#,##0", size=11)
ch.plots[0].gap_width = 60
textbox(s, 0.45, 4.35, 7.4, 2.45, [
    ("num", 0, "**At 500 tools the baseline cannot run:** the request exceeds the provider's 128-tool cap."),
    ("num", 0, "**Retrieval agent prompt is ~4,000 tokens at every N**; crossover with the baseline lies between 10 and 50 tools."),
    ("num", 0, "**Small sample:** the Groq free tier limited this to 4 test queries per setting, so it is a functional check, not a precise accuracy estimate."),
], size=14, space_after=6, name="AgentNotes")

# ================================================================ RESULTS: web app
s = new_slide("Results", "Web application: baseline vs retrieval agent, side by side")
s.shapes.add_picture(SP + "/docx/word/media/image9.png", Inches(0.45), Inches(1.6), height=Inches(5.2))
textbox(s, 7.05, 1.65, 5.85, 5.1, [
    "**Query:** \"Is it raining in Mumbai right now?\" at **30 tools**.",
    ("dot", 0, "Both agents call the correct tool, **utility.get_current_weather**."),
    ("dot", 0, "Tool-context tokens: **2,874** (baseline) vs **619** (retrieval)."),
    ("dot", 0, "The top-k table shows **per-ranker scores**: the correct tool is ranked 1st by both BM25 and dense; its neighbour, the forecast tool, is 2nd."),
    ("dot", 0, "Preset queries cover single, multi-tool, ambiguous and **near-duplicate traps**."),
    "Stack: **React + Vite** front end, **FastAPI** back end, Groq LLM.",
], size=15, space_after=8, name="WebNotes")

# ================================================================ RESULTS: recall vs N
s = new_slide("Results", "Hybrid retrieval degrades far more slowly than BM25 as tools grow")
cd = CategoryChartData()
cd.categories = ["10", "50", "100", "200", "500"]
cd.add_series("BM25", (0.722, 0.698, 0.661, 0.601, 0.490))
cd.add_series("Dense (bge)", (0.984, 0.907, 0.819, 0.754, 0.688))
cd.add_series("Hybrid RRF", (0.984, 0.925, 0.841, 0.748, 0.669))
cd.add_series("Hybrid + rerank + expansion", (0.964, 0.913, 0.889, 0.823, 0.752))
cd.add_series("… without dense (best)", (0.929, 0.925, 0.895, 0.859, 0.770))
gf = s.shapes.add_chart(XL_CHART_TYPE.LINE_MARKERS, Inches(0.45), Inches(1.6), Inches(8.1), Inches(5.2), cd)
ch = gf.chart
style_chart(ch, legend=True, title="Recall@5 on the test split")
quiet_axes(ch, val_title="Recall@5", cat_title="Number of tools (N)", val_fmt="0.00", vmin=0.4, vmax=1.0)
color_series(ch, [RGBColor(0xA6, 0xA6, 0xA6), RGBColor(0x2E, 0x75, 0xB6), RGBColor(0xED, 0x7D, 0x31), NAVY, RED],
             line=True)
textbox(s, 8.85, 1.7, 4.05, 5.05, [
    ("num", 0, "**Every method loses accuracy** as distractors are added."),
    ("num", 0, "**At 500 tools:** BM25 0.490, dense 0.688, full hybrid 0.752, best 0.770."),
    ("num", 0, "**Up to 200 tools** the hybrid + expansion variants keep 0.82-0.86."),
    ("num", 0, "**The 0.85 target** at 500 tools is not met yet."),
], size=15, space_after=10, name="RecallNotes")

# ================================================================ RESULTS: metrics table
s = new_slide("Results", "Retrieval metrics at 500 tools (test split)")
rows = [
    ["Configuration", "R@1", "R@3", "R@5", "R@10", "MRR", "NDCG@5", "p50 (ms)"],
    ["BM25", "0.224", "0.425", "0.490", "0.585", "0.411", "0.393", "0.7"],
    ["Dense (bge)", "0.409", "0.609", "0.688", "0.754", "0.584", "0.586", "0.1"],
    ["Dense (e5)", "0.343", "0.496", "0.597", "0.744", "0.521", "0.495", "0.2"],
    ["Hybrid RRF", "0.355", "0.544", "0.669", "0.760", "0.553", "0.543", "0.8"],
    ["Hybrid RRF + expansion", "0.379", "0.655", "0.756", "0.895", "0.626", "0.614", "1.5"],
    ["Hybrid + rerank", "0.377", "0.641", "0.722", "0.817", "0.595", "0.595", "35.7"],
    ["Hybrid + rerank + expansion", "0.371", "0.653", "0.752", "**0.901**", "0.614", "0.607", "38.9"],
    ["  … + fallback", "0.383", "0.677", "0.764", "**0.901**", "0.631", "0.624", "47.6"],
    ["  … without dense (best)", "**0.425**", "**0.694**", "**0.770**", "0.853", "**0.642**", "**0.641**", "37.9"],
]
table(s, 0.45, 1.6, 12.45, rows, col_w=[3.6, 1.1, 1.1, 1.1, 1.1, 1.1, 1.3, 1.3], size=14, row_h=0.42)
textbox(s, 0.45, 5.9, 12.45, 0.9, [
    "**Expansion lifts Recall@10 to 0.90**, so the right tool is almost always in a slightly larger list; the remaining errors are mostly **ordering** within the top few.",
], size=15, name="MetricsNote")

# ================================================================ RESULTS: expansion
s = new_slide("Results", "Synthetic query expansion helps every retriever")
cd = CategoryChartData()
cd.categories = ["BM25", "Dense (bge)", "Dense (e5)", "Hybrid RRF", "Hybrid + rerank"]
cd.add_series("Without expansion", (0.490, 0.688, 0.597, 0.669, 0.722))
cd.add_series("With expansion", (0.659, 0.710, 0.653, 0.756, 0.752))
gf = s.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(0.45), Inches(1.6), Inches(8.1), Inches(5.2), cd)
ch = gf.chart
style_chart(ch, legend=True, title="Recall@5 at 500 tools")
quiet_axes(ch, val_fmt="0.0", vmin=0, vmax=1.0)
color_series(ch, [RGBColor(0xA6, 0xA6, 0xA6), NAVY])
labels(ch.plots[0], fmt="0.000", size=11)
ch.plots[0].gap_width = 70
table(s, 8.85, 1.75, 4.05, [
    ["Retriever", "Gain"],
    ["BM25", "**+0.169**"],
    ["Hybrid RRF", "+0.087"],
    ["Dense (e5)", "+0.056"],
    ["Hybrid + rerank", "+0.030"],
    ["Dense (bge)", "+0.022"],
], col_w=[2.6, 1.45], size=14, row_h=0.45)
textbox(s, 8.85, 4.65, 4.05, 2.1, [
    "Largest gains on **ambiguous** queries (e.g. hybrid + rerank 0.538 → 0.769): example queries bridge the gap between user wording and tool descriptions.",
], size=14, name="ExpNote")

# ================================================================ RESULTS: ablation
s = new_slide("Results", "Ablation: remove one component from the full pipeline")
cd = CategoryChartData()
cd.categories = ["without expansion", "without BM25", "without rerank", "without dense"]
cd.add_series("Δ Recall@5", (-0.030, -0.012, 0.004, 0.018))
gf = s.shapes.add_chart(XL_CHART_TYPE.BAR_CLUSTERED, Inches(0.45), Inches(1.6), Inches(6.4), Inches(5.2), cd)
ch = gf.chart
style_chart(ch, legend=False, title="Change in Recall@5 vs full pipeline (0.752)")
quiet_axes(ch, val_fmt="+0.000;-0.000;0", vmin=-0.04, vmax=0.03)
ch.category_axis.tick_label_position = XL_TICK_LABEL_POSITION.LOW
sr = ch.plots[0].series[0]
sr.invert_if_negative = False
for i, v in enumerate((-0.030, -0.012, 0.004, 0.018)):
    pt = sr.points[i]; pt.format.fill.solid(); pt.format.fill.fore_color.rgb = RED if v < 0 else NAVY
    dPt = pt._ser.get_or_add_dPt_for_point(i)
    if dPt.find(qn("c:invertIfNegative")) is None:
        inv = etree.Element(qn("c:invertIfNegative")); inv.set("val", "0")
        dPt.find(qn("c:idx")).addnext(inv)
labels(ch.plots[0], fmt="+0.000;-0.000", size=12)
ch.plots[0].gap_width = 60
table(s, 7.15, 1.7, 5.75, [
    ["Configuration", "R@5", "MRR", "p50 ms"],
    ["Full pipeline", "0.752", "0.614", "38.9"],
    ["without BM25", "0.740", "0.608", "42.2"],
    ["without dense", "**0.770**", "**0.642**", "37.9"],
    ["without rerank", "0.756", "0.626", "**3.1**"],
    ["without expansion", "0.722", "0.595", "43.1"],
], col_w=[2.5, 1.05, 1.05, 1.15], size=14, row_h=0.45)
textbox(s, 7.15, 4.6, 5.75, 2.2, [
    ("dot", 0, "**Expansion is the most valuable component** (−0.030 when removed)."),
    ("dot", 0, "Dropping rerank costs no accuracy at depth 30 but is **12× faster**."),
    ("dot", 0, "Unexpectedly, removing **dense** slightly improves Recall@5."),
], size=14, space_after=6, name="AblNotes")

# ================================================================ RESULTS: rerank depth
s = new_slide("Results", "Reranking depth matters more than reranking itself")
cd = CategoryChartData()
cd.categories = ["none", "top-10", "top-20", "top-30", "top-50"]
cd.add_series("Recall@5", (0.756, 0.841, 0.817, 0.752, 0.740))
gf = s.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(0.45), Inches(1.6), Inches(7.2), Inches(5.2), cd)
ch = gf.chart
style_chart(ch, legend=False, title="Recall@5 at 500 tools vs candidates reranked")
quiet_axes(ch, val_fmt="0.00", vmin=0.6, vmax=0.9, cat_title="Cross-encoder reranking depth")
sr = ch.plots[0].series[0]
for i in range(5):
    pt = sr.points[i]; pt.format.fill.solid(); pt.format.fill.fore_color.rgb = RED if i == 1 else NAVY
labels(ch.plots[0], fmt="0.000", size=12)
ch.plots[0].gap_width = 70
table(s, 7.95, 1.7, 4.95, [
    ["Depth", "R@5", "p50 ms", "p95 ms"],
    ["none", "0.756", "1.5", "2.4"],
    ["**top-10**", "**0.841**", "24.8", "32.0"],
    ["top-20", "0.817", "26.4", "37.1"],
    ["top-30", "0.752", "25.5", "31.2"],
    ["top-50", "0.740", "41.5", "54.4"],
], col_w=[1.5, 1.15, 1.15, 1.15], size=14, row_h=0.45)
textbox(s, 7.95, 4.6, 4.95, 2.2, [
    "Reranking only the **top 10** fused candidates gives **0.841**, close to the 0.85 target, at ~25 ms. Depth 10 was also chosen **independently on the dev split**.",
], size=14, name="RerankNote")

# ================================================================ RESULTS: latency
s = new_slide("Results", "search_tools latency at 500 tools (uncached)")
cd = CategoryChartData()
cd.categories = ["Hybrid RRF\nGPU", "Hybrid RRF\nCPU", "+ rerank\nGPU", "+ rerank\nCPU"]
cd.add_series("p95 latency (ms)", (19.9, 64.1, 82.1, 1448.7))
cd.add_series("Budget (ms)", (100, 100, 500, 500))
gf = s.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(0.45), Inches(1.6), Inches(7.2), Inches(5.2), cd)
ch = gf.chart
style_chart(ch, legend=True, title="p95 latency vs budget")
quiet_axes(ch, val_fmt="#,##0", vmin=0, val_title="ms")
color_series(ch, [NAVY, RGBColor(0xA6, 0xA6, 0xA6)])
pt = ch.plots[0].series[0].points[3]; pt.format.fill.solid(); pt.format.fill.fore_color.rgb = RED
labels(ch.plots[0], fmt="#,##0.0", size=11)
ch.plots[0].gap_width = 60
table(s, 7.95, 1.7, 4.95, [
    ["Config", "p50", "p95", "Met"],
    ["RRF, CPU", "52.4", "64.1", "**Yes**"],
    ["RRF, GPU", "15.8", "19.9", "**Yes**"],
    ["Rerank, CPU", "1,064", "1,449", "**No**"],
    ["Rerank, GPU", "66.0", "82.1", "**Yes**"],
], col_w=[1.9, 1.0, 1.0, 1.05], size=14, row_h=0.45,
    cell_colors={(1, 3): GREEN, (2, 3): GREEN, (3, 3): RED, (4, 3): GREEN})
textbox(s, 7.95, 4.2, 4.95, 2.6, [
    ("dot", 0, "Hybrid retrieval fits the **100 ms** budget on CPU and GPU."),
    ("dot", 0, "The cross-encoder needs a **GPU** (82 ms) or a smaller depth; on CPU it takes 1.45 s at p95."),
], size=14, space_after=6, name="LatNotes")

# ================================================================ RESULTS: decomposition + errors
s = new_slide("Results", "Multi-tool queries and the most-confused tools")
textbox(s, 0.45, 1.6, 6.0, 0.4, ["**Query decomposition (multi-tool, 500 tools)**"], size=15, name="DecHead")
table(s, 0.45, 2.05, 6.0, [
    ["Configuration", "Multi R@5", "Full cov@5"],
    ["Hybrid + rerank", "**0.746**", "**0.524**"],
    ["  + decompose", "0.389", "0.143"],
    ["Hybrid + rerank + exp.", "0.722", "0.476"],
    ["  + decompose", "0.460", "0.143"],
], col_w=[3.0, 1.5, 1.5], size=14, row_h=0.45)
textbox(s, 0.45, 4.45, 6.0, 2.35, [
    "Decomposition **hurt** multi-tool coverage: split sub-queries were too short to retrieve well. The agent searching **once per action** works better.",
], size=14, name="DecNote")
textbox(s, 6.85, 1.6, 6.05, 0.4, ["**Top-1 retrieval errors (sample)**"], size=15, name="ErrHead")
table(s, 6.85, 2.05, 6.05, [
    ["Expected", "Chosen instead"],
    ["timetable.find_free_slots", "gcal.find_free_time"],
    ["tasks.list_tasks", "tasks.get_tasks_due"],
    ["notes.list_notes", "notes.search_notes"],
    ["utility.get_exchange_rate", "utility.convert_currency"],
    ["utility.get_air_quality", "envdata.get_pollen_count"],
], col_w=[3.05, 3.0], size=13, row_h=0.45)
textbox(s, 6.85, 4.9, 6.05, 1.9, [
    "Errors are between **semantically adjacent** tools; 3 are known near-duplicate pairs. The LLM can still separate them by reading full descriptions before loading.",
], size=14, name="ErrNote")

# ================================================================ discussion
s = new_slide("Discussion")
def card(x, head, lines, fill):
    box = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(1.3), Inches(6.05), Inches(5.45))
    box.adjustments[0] = 0.05
    box.fill.solid(); box.fill.fore_color.rgb = fill; box.line.fill.background(); box.shadow.inherit = False
    box.text_frame.text = ""
    textbox(s, x + 0.2, 1.4, 5.65, 0.6, ["**" + head + "**"], size=20, color=NAVY, space_after=0)
    textbox(s, x + 0.2, 2.05, 5.65, 4.6, [("dot", 0, l) for l in lines], size=15, space_after=10)
card(0.45, "What worked", [
    "Prompt size is **independent of the number of tools** (98.4% smaller at 500).",
    "Agents work with collections the provider **rejects outright**.",
    "**Query expansion** is the single most valuable component.",
    "Hybrid search fits **interactive latency**; rerank on GPU.",
    "Standard **MCP server**: any MCP client can use it unchanged.",
], RGBColor(0xE8, 0xF1, 0xE9))
card(6.85, "What fell short", [
    "Recall@5 at 500 tools is **0.770**, below the 0.85 target (0.841 only with top-10 rerank).",
    "Plain **RRF fusion** (0.669) is below dense alone (0.688).",
    "**Decomposition** cut multi-tool coverage (0.476 → 0.143).",
    "Cross-encoder on **CPU** exceeds the 500 ms budget.",
    "End-to-end agent test is **small** (4 queries per setting).",
], RGBColor(0xFB, 0xE9, 0xE7))

# ================================================================ conclusion
s = new_slide("Conclusion")
textbox(s, 0.45, 1.2, 12.45, 2.4, [
    "**Conclusion:** Built a retrieval layer and Registry MCP server that let an LLM agent use a **500-tool** collection while seeing only **~580 tokens** of tool schemas. A hybrid BM25 + dense + RRF + cross-encoder pipeline with synthetic query expansion finds the right tool, and a reproducible harness measures accuracy, tokens and latency from 10 to 500 tools.",
], size=16, name="Conclusion")
textbox(s, 0.45, 2.85, 12.45, 0.5, ["**Future Scope:**"], size=16, name="FutureHead")
textbox(s, 0.45, 3.3, 12.45, 2.0, [
    ("dot", 0, "Make **top-10 reranking** the default and **fine-tune the reranker** on tool descriptions to close the gap to 0.85."),
    ("dot", 0, "**Weighted fusion** instead of equal-weight RRF; model-guided planning instead of heuristic decomposition."),
    ("dot", 0, "**Larger end-to-end evaluation** with more queries and models; prefetch mode to save one LLM call per request."),
], size=16, space_after=10, name="Future")
for i, (b, l) in enumerate([("500", "tools behind 2 meta-tools"), ("98.4%", "fewer tool tokens at 500 tools"),
                            ("0.841", "Recall@5 with top-10 rerank"), ("64 ms", "p95 search latency on CPU")]):
    stat(s, 0.45 + i * 3.17, 5.35, 2.95, 1.4, b, l, big_size=30, label_size=13)

prs.save(OUT)
print("saved", OUT, len(prs.slides), "slides")
