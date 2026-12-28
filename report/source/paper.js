// Builds an IEEE conference-format (US Letter, two-column) draft paper.
// usage: node paper.js <out.docx>
const fs = require("fs");
const path = require("path");
const {
  Document, Packer, Paragraph, TextRun, ImageRun, AlignmentType, TabStopType, SectionType,
  Table, TableRow, TableCell, WidthType, BorderStyle, LevelFormat, HighlightColor, VerticalAlign,
} = require("docx");

const IMG = path.join(__dirname, "img");
const OUT = process.argv[2];
const FONT = "Times New Roman";
const COL = 5040; // 3.5 in column

// ------------------------------------------------------------------ inline markup
// **bold**, *italic*, `code`, ^^placeholder^^, _{sub}
function runs(text, base = {}) {
  const size = base.size || 20;
  const out = [];
  const re = /(\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`|\^\^[^^]+\^\^|_\{[^}]+\})/g;
  let last = 0, m;
  const push = (t, extra = {}) => out.push(new TextRun({ text: t, font: FONT, ...base, size, ...extra }));
  while ((m = re.exec(text))) {
    if (m.index > last) push(text.slice(last, m.index));
    const t = m[0];
    if (t.startsWith("**")) push(t.slice(2, -2), { bold: true });
    else if (t.startsWith("*")) push(t.slice(1, -1), { italics: true });
    else if (t.startsWith("`")) out.push(new TextRun({ text: t.slice(1, -1), font: "Courier New", size: size - 2 }));
    else if (t.startsWith("^^")) push(t.slice(2, -2), { highlight: HighlightColor.YELLOW });
    else push(t.slice(2, -1), { subScript: true });
    last = m.index + t.length;
  }
  if (last < text.length) push(text.slice(last));
  return out;
}
// body paragraph (first-line indent, justified, no space between paragraphs)
const P = (text, o = {}) => new Paragraph({
  children: runs(text, o.run), alignment: o.align ?? AlignmentType.JUSTIFIED,
  indent: o.noIndent ? undefined : { firstLine: 288 }, spacing: { after: o.after ?? 0, before: o.before ?? 0, line: 240 },
  keepNext: o.keepNext || false,
});
const ROMAN = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII"];
let sec = 0, sub = 0;
const H1 = (title) => { sub = 0; return new Paragraph({
  alignment: AlignmentType.CENTER, spacing: { before: 160, after: 80 }, keepNext: true,
  children: [new TextRun({ text: `${ROMAN[sec++]}. `, font: FONT, size: 20 }), new TextRun({ text: title, font: FONT, size: 20, smallCaps: true })],
}); };
const H1u = (title) => new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 160, after: 80 }, keepNext: true,
  children: [new TextRun({ text: title, font: FONT, size: 20, smallCaps: true })] });
const H2 = (title) => new Paragraph({
  spacing: { before: 120, after: 60 }, keepNext: true,
  children: [new TextRun({ text: `${String.fromCharCode(65 + sub++)}. ${title}`, font: FONT, size: 20, italics: true })],
});
const bullets = (items) => items.map((t) => new Paragraph({
  children: runs(t), numbering: { reference: "bul", level: 0 }, alignment: AlignmentType.JUSTIFIED, spacing: { after: 0, line: 240 },
}));
// equation line: centred formula, right-aligned number
const EQ = (parts, n) => new Paragraph({
  tabStops: [{ type: TabStopType.CENTER, position: COL / 2 }, { type: TabStopType.RIGHT, position: COL }],
  spacing: { before: 80, after: 80 },
  children: [new TextRun({ text: "\t", font: FONT, size: 20 }), ...parts, new TextRun({ text: `\t(${n})`, font: FONT, size: 20 })],
});
const t = (text, o = {}) => new TextRun({ text, font: FONT, size: 20, ...o });

let figN = 0, tabN = 0;
function figure(file, caption) {
  const b = fs.readFileSync(path.join(IMG, file));
  const w = b.readUInt32BE(16), h = b.readUInt32BE(20);
  const width = 3.4 * 96, height = width * h / w;
  figN++;
  return [
    new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 120, after: 60 }, keepNext: true,
      children: [new ImageRun({ type: "png", data: b, transformation: { width, height } })] }),
    new Paragraph({ alignment: AlignmentType.JUSTIFIED, spacing: { after: 160 },
      children: [new TextRun({ text: `Fig. ${figN}. `, font: FONT, size: 16 }), ...runs(caption, { size: 16 })] }),
  ];
}
const border = { style: BorderStyle.SINGLE, size: 4, color: "000000" };
const none = { style: BorderStyle.NONE, size: 0, color: "FFFFFF" };
function table(rows, widthsIn, caption) {
  tabN++;
  const tw = widthsIn.map((x) => Math.round(x * 1440));
  tw[tw.length - 1] += COL - tw.reduce((a, b) => a + b, 0);
  return [
    new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 160, after: 0 }, keepNext: true,
      children: [new TextRun({ text: `TABLE ${ROMAN[tabN - 1]}`, font: FONT, size: 16 })] }),
    new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 60 }, keepNext: true,
      children: [new TextRun({ text: caption, font: FONT, size: 16, smallCaps: true })] }),
    new Table({
      width: { size: COL, type: WidthType.DXA }, columnWidths: tw, alignment: AlignmentType.CENTER,
      rows: rows.map((r, i) => new TableRow({ cantSplit: true, tableHeader: i === 0, children: r.map((cell, j) => new TableCell({
        width: { size: tw[j], type: WidthType.DXA }, verticalAlign: VerticalAlign.CENTER,
        borders: { top: border, bottom: border, left: border, right: border },
        margins: { top: 20, bottom: 20, left: 50, right: 50 },
        children: [new Paragraph({ keepNext: i < rows.length - 1, alignment: j === 0 ? AlignmentType.LEFT : AlignmentType.CENTER,
          children: runs(String(cell), { size: 16, bold: i === 0 }) })],
      })) })),
    }),
    new Paragraph({ spacing: { after: 120 }, children: [] }),
  ];
}

// ------------------------------------------------------------------ title block
const TITLE = "Scalable Tool Retrieval for LLM Agents: Dynamic Tool Discovery over 500 MCP Tools";
const head = [];
head.push(new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 240 }, children: [new TextRun({ text: TITLE, font: FONT, size: 48 })] }));
const authors = [
  ["Aditya Sridhar", "1RV24CS018"],
  ["Akshay Avinash", "1RV24CS027"],
  ["Dr. Chethana R. Murthy", null],
];
const authorCell = ([name, usn]) => new TableCell({
  width: { size: 3480, type: WidthType.DXA }, borders: { top: none, bottom: none, left: none, right: none },
  children: [
    new Paragraph({ alignment: AlignmentType.CENTER, children: [new TextRun({ text: name, font: FONT, size: 22 })] }),
    new Paragraph({ alignment: AlignmentType.CENTER, children: [new TextRun({ text: "Dept. of Computer Science and Engineering", font: FONT, size: 20, italics: true })] }),
    new Paragraph({ alignment: AlignmentType.CENTER, children: [new TextRun({ text: "RV College of Engineering", font: FONT, size: 20, italics: true })] }),
    new Paragraph({ alignment: AlignmentType.CENTER, children: [new TextRun({ text: "Bengaluru, India", font: FONT, size: 20 })] }),
    new Paragraph({ alignment: AlignmentType.CENTER, children: runs(usn ? "^^[email]^^" : "^^[email]^^", { size: 20 }) }),
  ],
});
head.push(new Table({ width: { size: 10440, type: WidthType.DXA }, columnWidths: [3480, 3480, 3480],
  borders: { top: none, bottom: none, left: none, right: none, insideHorizontal: none, insideVertical: none },
  rows: [new TableRow({ children: authors.map(authorCell) })] }));
head.push(new Paragraph({ spacing: { after: 200 }, children: [] }));

// ------------------------------------------------------------------ body
const B = [];
const abs = (label, text) => new Paragraph({ alignment: AlignmentType.JUSTIFIED, indent: { firstLine: 202 }, spacing: { after: 120 },
  children: [new TextRun({ text: label, font: FONT, size: 18, bold: true, italics: true }), ...runs(text, { size: 18, bold: true })] });
B.push(abs("Abstract—", "Large language model (LLM) agents call external tools by reading a JSON schema for every tool in their prompt. With the Model Context Protocol (MCP), an agent can be connected to hundreds of tools, but placing every schema in every prompt makes the prompt grow linearly with the number of tools, runs into provider limits and exposes the model to many look-alike tools. We treat tool selection as a retrieval problem. A Registry MCP server exposes two meta-tools, search_tools and load_tool, so that the agent starts with only these two and loads the tools it needs on demand. Behind the registry, a hybrid pipeline combines BM25 with dense embeddings, fuses the rankings with Reciprocal Rank Fusion, reranks candidates with a cross-encoder and enriches tool descriptions with synthetic example queries. We evaluate on a 500-tool corpus, with 66 executable tools on nine sandboxed MCP servers and 434 realistic distractors, using 120 labelled queries over nested tool sets of 10 to 500 tools. At 500 tools the full pipeline reaches a Recall@5 of 0.752, against 0.490 for BM25 and 0.688 for dense retrieval, and 0.841 with a shallower reranking depth. The retrieval agent spends 581 tool-schema tokens per prompt against 46,490 for an all-tools baseline, a 98.4% reduction. In end-to-end runs with a hosted model, the baseline request was rejected at 500 tools, while the retrieval agent selected the correct tool in every evaluated case."));
B.push(abs("Index Terms—", "large language models, tool learning, Model Context Protocol, information retrieval, hybrid search, reranking"));

B.push(H1("Introduction"));
B.push(P("LLMs increasingly act as agents that read files, query databases, send e-mail and call web services. They do so through tool calling: the model receives a list of functions, each with a name, a natural-language description and a JSON Schema for its parameters, and it answers with a structured call that the application executes [1], [2], [4]. The Model Context Protocol (MCP) standardises this arrangement, so that a single client can be connected to servers for the file system, source control, e-mail, calendars and databases at once [5]. As more servers are connected, the number of available tools quickly reaches the hundreds."));
B.push(P("The common practice of sending every tool schema with every request does not scale. In our corpus a schema costs about 93 tokens, so 500 tools add roughly 46,000 tokens to each model call before the user's request is read. OpenAI-compatible APIs accept at most 128 tools per request, so beyond that size the call is rejected outright. Finally, the more near-duplicate tools the model sees, such as `send_email` and `send_email_draft`, the easier it is to call the wrong one."));
B.push(P("We address the question of how an agent can use a large, growing collection of MCP tools while keeping its prompt small and constant, without losing tool-selection accuracy. Our answer is to treat tool selection as information retrieval and to expose retrieval itself as an MCP server. The agent searches the registry in plain language, loads only the tools it needs and calls them through the same protocol. The contributions of this paper are:"));
B.push(...bullets([
  "A Registry MCP server with two meta-tools, `search_tools` and `load_tool`, which loads tools dynamically through the standard `tools/list_changed` notification and proxies calls to the owning servers, so that existing MCP clients can use it unchanged.",
  "A hybrid retrieval pipeline that combines BM25, dense embeddings, Reciprocal Rank Fusion (RRF), cross-encoder reranking, synthetic query expansion and a confidence-based fallback.",
  "A reproducible evaluation over nested tool sets from 10 to 500 tools, with executable sandboxed tools, deliberate near-duplicates and 120 labelled queries, which measures retrieval accuracy, prompt tokens, latency and end-to-end agent behaviour against an all-tools baseline.",
]));

B.push(H1("Related Work"));
B.push(H2("Tool Use in Language Models"));
B.push(P("Toolformer showed that a model can learn when to call simple APIs from self-generated data [1], and ReAct interleaves reasoning steps with actions [4]. ToolLLM built the ToolBench dataset of more than 16,000 real-world APIs and paired a fine-tuned model with a neural API retriever [2]. Gorilla fine-tuned a model to write API calls and showed that coupling it with a document retriever helps it adapt to API changes [3]. These approaches train or fine-tune the model; our method needs no training and works with any tool-calling model through MCP."));
B.push(H2("Retrieval Methods"));
B.push(P("BM25 remains a strong lexical baseline [6]. Dense retrievers encode queries and documents into a shared vector space [7], [14]; we use the BGE [8] and E5 [9] embedding families and FAISS for exact inner-product search [13]. RRF combines ranked lists without score calibration [10], and cross-encoders rerank a short candidate list by reading the query and document together [11]. Document expansion with predicted queries improves lexical matching of short documents [12], which motivates our synthetic example queries for tools."));
B.push(H2("Retrieval for Tool Selection"));
B.push(P("Recent work applies retrieval directly to tool selection. RAG-MCP retrieves MCP tool descriptions before prompting to reduce prompt bloat [15], and the ToolRet benchmark reports that general-purpose retrievers perform poorly on tool retrieval [16]. Our work differs in three ways: retrieval is itself exposed as a standards-compliant MCP server with dynamic loading, the evaluation scales the collection in nested steps up to 500 tools with labelled hard negatives, and the end-to-end comparison runs both agents against the same executable tools under real provider limits."));

B.push(H1("System Design"));
B.push(H2("Overview"));
B.push(P("Fig. 1 shows the system in three stages. Offline, the tools hosted on MCP servers are enriched and indexed into lexical and vector indexes. Online, the Registry MCP server runs the retrieval pipeline behind two meta-tools: a request is optionally decomposed, ranked by BM25 and dense retrieval, fused, reranked and checked against a confidence threshold, with one reformulated retry if the check fails. The agent starts with only the two meta-tools and, for each action a request needs, searches, loads the best match and calls it; the result or error then informs its next step."));
B.push(...figure("p_arch.png", "System methodology. Offline indexing (top) feeds the retrieval pipeline inside the Registry MCP server (middle); the agent (bottom) is connected only to the registry. Numbers give the order of one tool-use step; dashed arrows are optional or feedback paths."));
B.push(H2("Tool Corpus and Queries"));
B.push(P("The corpus contains 500 tools on 84 servers. Sixty-six are executable: 27 on four custom FastMCP servers (timetable, notes, tasks and weather-currency) and 39 on Python ports of five open-source MCP servers (filesystem, GitHub, fetch, SQLite and Gmail). All of them run against a sandbox with seed files, a SQLite database and JSON stores; network services are mocked and the reference date is fixed. The other 434 tools are realistic definitions from public registries (175) and synthetic distractors (259) that return a recorded acknowledgement when called. Thirty-seven hard-negative pairs record tools that are known to be confusable. The 120 labelled queries comprise 72 single-tool, 30 multi-tool and 18 ambiguous requests, each with its ground-truth tools, split into 36 development and 84 test queries."));
B.push(H2("Indexing and Hybrid Retrieval"));
B.push(P("Each tool is indexed by its name, description and parameter names. For BM25, identifiers are split on snake_case and camelCase, so that `get_tasks_due` matches \"tasks due\". For dense retrieval, each tool is encoded into a normalised 768-dimensional vector and stored in a FAISS inner-product index. Every tool is also enriched with four synthetic example requests on average. With expansion enabled, each example becomes an additional vector *V*_{t} of tool *t*, and the dense score of query *q* is"));
B.push(EQ([t("s", { italics: true }), t("(", {}), t("q", { italics: true }), t(", "), t("t", { italics: true }), t(") = max"), t("v∈V", { italics: true, subScript: true }), t("t", { italics: true, subScript: true }), t("  cos("), t("q", { italics: true }), t(", "), t("v", { italics: true }), t(").")], 1));
B.push(P("The two rankings are fused with RRF, where *R* is the set of rankers, rank_{r}(*t*) is the position of tool *t* in ranking *r* and *k* is a smoothing constant (60 by default, 10 after tuning):", { noIndent: false }));
B.push(EQ([t("RRF("), t("t", { italics: true }), t(") = Σ"), t("r∈R", { italics: true, subScript: true }), t("  1 / ("), t("k", { italics: true }), t(" + rank"), t("r", { italics: true, subScript: true }), t("("), t("t", { italics: true }), t(")).")], 2));
B.push(P("The top fused candidates are rescored jointly with the query by the `bge-reranker-base` cross-encoder. If the best score falls below a threshold tuned on the development split, the query is reformulated once and retried with twice as many results. An optional decomposition stage splits multi-action requests into sub-queries."));
B.push(H2("Registry MCP Server"));
B.push(P("The registry wraps the pipeline behind two meta-tools. `search_tools(query, k)` returns the top-*k* tools with a short description and score. `load_tool(name)` adds the tool's full schema to the registry's tool list and emits the MCP `tools/list_changed` notification, so that the client refreshes its tool list and the model can call the tool on its next step. Calls to loaded tools are proxied to the owning server. If a call fails, the next search is widened and the agent is prompted to search again. The registry speaks MCP over stdio and HTTP, so any MCP client can use it."));
B.push(H2("Agents"));
B.push(P("The *baseline agent* receives all *N* tool schemas in its prompt and calls tools directly. The *retrieval agent* receives a short system prompt and only the two meta-tools. Both agents use the same model, tool servers and sandbox, and the sandbox is reset before every query, so that any difference comes only from how tools are exposed. The model is accessed through a common interface with backends for the Groq API, Ollama, local Hugging Face models and a deterministic mock; responses are cached on disk for reproducibility."));
B.push(H2("Robust Tool Calling"));
B.push(P("During testing, the hosted model often produced malformed tool calls, such as a misspelled tool name (`search_function` for `search_tools`) or a parameter without its name, which the provider rejects before returning a response. We added a strict repair step that maps the rejected output to an offered tool only when the tool name resolves unambiguously and every required argument can be recovered; otherwise the call is resampled up to three times at a higher temperature. On a set of six test queries that previously failed four times, all six then completed, with seven rejections repaired and two resampled. The same handling applies to both agents."));

B.push(H1("Experimental Setup"));
B.push(P("For each query and tool count *N* ∈ {10, 50, 100, 200, 500}, the tool set contains the query's ground-truth tools followed by the first *N* − |*G*| tools of one seeded random permutation of the corpus. The sets are therefore nested, always contain the correct answer, and larger sets only add distractors. Retrieval is measured with Recall@*k* (the fraction of ground-truth tools in the top *k*), MRR and nDCG@5 on the test split. Prompt cost is measured with the model's tokenizer. Latency is the uncached time of one `search_tools` call over all 500 tools, reported as p50 and p95."));
B.push(P("Dense retrieval uses `bge-base-en-v1.5` [8] and `e5-base-v2` [9]; reranking uses `bge-reranker-base`. The agent model is `qwen3.8-27b` on the Groq API at temperature 0. All tuning, including the RRF constant, candidate depth, reranking depth and fallback threshold, was done on the development split only. Experiments ran on a laptop with an 8 GB NVIDIA GPU, and latency was measured on both the CPU and the GPU."));

B.push(H1("Results"));
B.push(H2("Retrieval Accuracy at Scale"));
B.push(P("Table I and Fig. 2 show Recall@5 as the collection grows. All methods lose accuracy as distractors are added, but the hybrid configurations degrade more slowly than BM25. At 500 tools, BM25 reaches 0.490 and dense retrieval 0.688, while the full pipeline with reranking and expansion reaches 0.752 and the fallback variant 0.764, with Recall@10 of 0.901. Plain RRF without reranking (0.669) is slightly below dense retrieval alone, so fusion pays off only together with reranking and expansion."));
B.push(...table([
  ["Method", "10", "50", "100", "200", "500"],
  ["BM25", "0.722", "0.698", "0.661", "0.601", "0.490"],
  ["Dense (bge)", "0.984", "0.907", "0.819", "0.754", "0.688"],
  ["Hybrid RRF", "0.984", "0.925", "0.841", "0.748", "0.669"],
  ["Hybrid + rerank", "0.964", "0.925", "0.865", "0.841", "0.722"],
  ["Full pipeline", "0.964", "0.913", "0.889", "0.823", "0.752"],
  ["Full + fallback", "0.964", "0.913", "0.865", "0.812", "**0.764**"],
], [1.25, 0.45, 0.45, 0.45, 0.45, 0.45], "Recall@5 on the Test Split vs. Number of Tools"));
B.push(...figure("p_recall.png", "Recall@5 on the test split as the tool collection grows from 10 to 500 tools."));
B.push(H2("Prompt Cost"));
B.push(P("Table II and Fig. 3 compare the tokens spent on tool schemas in a single prompt. The baseline grows linearly, from 905 tokens at 10 tools to 46,490 at 500. The retrieval agent's tool context stays at about 580 tokens regardless of collection size, because it sees only the meta-tools and the few tools it loads: a 98.4% reduction at 500 tools, with at most 1.7% variation from its size at 10 tools. Beyond 128 tools the baseline cannot be sent to the provider at all."));
B.push(...table([
  ["Tools (N)", "Baseline", "Retrieval", "Reduction"],
  ["10", "905", "575", "27.0%"],
  ["50", "4,631", "584", "84.5%"],
  ["100", "9,218", "585", "92.2%"],
  ["200", "18,263", "584", "96.0%"],
  ["500", "46,490", "581", "**98.4%**"],
], [0.9, 0.9, 0.9, 0.8], "Tool-Schema Tokens per Prompt"));
B.push(...figure("p_tokens.png", "Tool-schema tokens per prompt (log–log). The dotted line marks the 128-tool limit of OpenAI-compatible APIs."));
B.push(H2("End-to-End Agents"));
B.push(P("Table III reports complete agent runs. Because of free-tier rate limits, four test queries were run per tool count, so these results are a functional check rather than a precise accuracy estimate. Both agents chose the correct tool for every query at 10 and 50 tools. At 500 tools the baseline request was rejected by the provider, while the retrieval agent still chose correctly in every case. The retrieval agent's total prompt, summed over all model calls of a query, stayed almost constant (3,991 to 4,073 tokens), whereas the baseline's grew from 2,592 to 10,059 tokens between 10 and 50 tools. At 10 tools the retrieval agent uses more tokens than the baseline because of its extra search and load calls; the crossover lies between 10 and 50 tools."));
B.push(...table([
  ["N", "Baseline correct", "Baseline tokens", "Ours correct", "Ours tokens"],
  ["10", "4/4", "2,592", "4/4", "3,991"],
  ["50", "4/4", "10,059", "4/4", "4,049"],
  ["500", "0/4 (rejected)", "—", "4/4", "4,073"],
], [0.45, 0.85, 0.75, 0.7, 0.75], "End-to-End Agent Results (4 Test Queries per Setting)"));
B.push(H2("Latency"));
B.push(P("Table IV gives the uncached latency of `search_tools` over 500 tools. Hybrid retrieval without reranking stays well under 100 ms on both devices. With reranking of 30 candidates, the GPU stays within a 500 ms budget at 82 ms p95, but the CPU needs 1.45 s, so reranking requires a GPU or a smaller depth for interactive use."));
B.push(...table([
  ["Configuration", "Device", "p50 (ms)", "p95 (ms)"],
  ["Hybrid RRF", "CPU", "52.4", "64.1"],
  ["Hybrid RRF", "GPU", "15.8", "19.9"],
  ["Hybrid + rerank", "CPU", "1,064.4", "1,448.7"],
  ["Hybrid + rerank", "GPU", "66.0", "82.1"],
], [1.3, 0.7, 0.75, 0.75], "search_tools Latency at 500 Tools"));
B.push(H2("Ablations and Reranking Depth"));
B.push(P("Table V removes one component at a time from the full pipeline at 500 tools. Synthetic query expansion is the most valuable component: removing it costs 0.030 Recall@5, and expansion improved every retriever (+0.169 for BM25, +0.087 for hybrid RRF and +0.030 for hybrid with reranking). Removing BM25 costs 0.012. Unexpectedly, removing the dense retriever raised Recall@5 to 0.770, the best value in the main grid, which suggests that the expanded BM25 and the reranker already cover most of what dense retrieval contributes at this scale."));
B.push(...table([
  ["Configuration", "R@1", "R@5", "MRR", "p50 (ms)"],
  ["Full pipeline", "0.371", "0.752", "0.614", "38.9"],
  ["− BM25", "0.383", "0.740", "0.608", "42.2"],
  ["− dense", "0.425", "**0.770**", "0.642", "37.9"],
  ["− rerank", "0.379", "0.756", "0.626", "3.1"],
  ["− expansion", "0.377", "0.722", "0.595", "43.1"],
], [1.2, 0.55, 0.55, 0.55, 0.65], "Ablation at 500 Tools (Test Split)"));
B.push(P("The depth of reranking matters more than whether reranking is used (Fig. 4). Rescoring only the top 10 fused candidates gives a Recall@5 of 0.841, against 0.756 without reranking and 0.752 at the default depth of 30, at a median latency of about 25 ms. A depth of 10 was also selected independently on the development split, which indicates that a deep reranking list lets the cross-encoder promote distractors."));
B.push(...figure("p_rerank.png", "Recall@5 (bars) and median search latency (line) at 500 tools for different reranking depths."));
B.push(H2("Error Analysis"));
B.push(P("Top-1 retrieval errors at 500 tools are mostly between semantically adjacent tools on different servers, for example `timetable.find_free_slots` and `gcal.find_free_time`, and several are known near-duplicate pairs. The agent can still separate such tools after retrieval, because it reads the full descriptions before loading one. The confidence fallback triggered on 32% of test queries. Query decomposition hurt: in the full pipeline it reduced full coverage of multi-tool requests in the top five from 0.476 to 0.143, because the sub-queries were too short to retrieve well, so the agent's own per-action searches are preferable."));

B.push(H1("Discussion and Limitations"));
B.push(P("The results support the central claim: retrieval-based tool discovery keeps the agent's prompt small and constant as the collection grows, and it lets the agent work with collections that the provider would otherwise reject. The token, context-stability and GPU latency targets were met. Several limitations remain. Recall@5 at 500 tools in the main grid (0.770 at best) falls short of our 0.85 target, which only the dev-tuned reranking depth approaches. The end-to-end evaluation is small, with four queries per setting and one model. Each loaded tool costs extra model calls, which adds latency and, as the malformed calls show, more opportunities for model errors. Finally, 434 of the 500 tools are definition-only, so task success is verified only for the executable subset."));

B.push(H1("Conclusion and Future Work"));
B.push(P("We presented a retrieval layer that lets an LLM agent use 500 MCP tools while seeing only the few it needs. A Registry MCP server with two meta-tools exposes a hybrid pipeline of BM25, dense retrieval, RRF, cross-encoder reranking and synthetic query expansion. At 500 tools the agent's tool context is 98.4% smaller than that of an all-tools baseline, retrieval reaches a Recall@5 of 0.752 to 0.841 depending on reranking depth, and the agent keeps working where the baseline request is rejected. Future work includes training the reranker on tool descriptions, learned fusion weights, model-guided planning for multi-step tasks, keeping frequently used tools loaded across turns, and a larger end-to-end evaluation with multiple models and task-success checks."));

B.push(H1u("Acknowledgment"));
B.push(P("The authors thank the Department of Computer Science and Engineering, RV College of Engineering, Bengaluru, for its support of this work."));

B.push(H1u("References"));
const refs = [
  "T. Schick et al., “Toolformer: Language models can teach themselves to use tools,” in *Proc. NeurIPS*, 2023.",
  "Y. Qin et al., “ToolLLM: Facilitating large language models to master 16000+ real-world APIs,” in *Proc. ICLR*, 2024.",
  "S. G. Patil, T. Zhang, X. Wang, and J. E. Gonzalez, “Gorilla: Large language model connected with massive APIs,” arXiv:2305.15334, 2023.",
  "S. Yao et al., “ReAct: Synergizing reasoning and acting in language models,” in *Proc. ICLR*, 2023.",
  "Anthropic, “Model Context Protocol specification,” 2024. [Online]. Available: https://modelcontextprotocol.io",
  "S. Robertson and H. Zaragoza, “The probabilistic relevance framework: BM25 and beyond,” *Found. Trends Inf. Retr.*, vol. 3, no. 4, pp. 333–389, 2009.",
  "V. Karpukhin et al., “Dense passage retrieval for open-domain question answering,” in *Proc. EMNLP*, 2020, pp. 6769–6781.",
  "S. Xiao, Z. Liu, P. Zhang, and N. Muennighoff, “C-Pack: Packaged resources to advance general Chinese embedding,” arXiv:2309.07597, 2023.",
  "L. Wang et al., “Text embeddings by weakly-supervised contrastive pre-training,” arXiv:2212.03533, 2022.",
  "G. V. Cormack, C. L. A. Clarke, and S. Büttcher, “Reciprocal rank fusion outperforms Condorcet and individual rank learning methods,” in *Proc. ACM SIGIR*, 2009, pp. 758–759.",
  "R. Nogueira and K. Cho, “Passage re-ranking with BERT,” arXiv:1901.04085, 2019.",
  "R. Nogueira, W. Yang, J. Lin, and K. Cho, “Document expansion by query prediction,” arXiv:1904.08375, 2019.",
  "J. Johnson, M. Douze, and H. Jégou, “Billion-scale similarity search with GPUs,” *IEEE Trans. Big Data*, vol. 7, no. 3, pp. 535–547, 2021.",
  "N. Reimers and I. Gurevych, “Sentence-BERT: Sentence embeddings using Siamese BERT-networks,” in *Proc. EMNLP-IJCNLP*, 2019, pp. 3982–3992.",
  "T. Gan and Q. Sun, “RAG-MCP: Mitigating prompt bloat in LLM tool selection via retrieval-augmented generation,” arXiv:2505.03275, 2025.",
  "Z. Shi et al., “Retrieval models aren't tool-savvy: Benchmarking tool retrieval for large language models,” arXiv:2503.01763, 2025.",
];
refs.forEach((r, i) => B.push(new Paragraph({
  alignment: AlignmentType.JUSTIFIED, spacing: { after: 30 }, indent: { left: 360, hanging: 360 },
  tabStops: [{ type: TabStopType.LEFT, position: 360 }],
  children: [new TextRun({ text: `[${i + 1}]\t`, font: FONT, size: 16 }), ...runs(r, { size: 16 })],
})));

// ------------------------------------------------------------------ document
const page = { size: { width: 12240, height: 15840 }, margin: { top: 1080, bottom: 1440, left: 900, right: 900, header: 720, footer: 720 } };
const doc = new Document({
  creator: "Aditya Sridhar, Akshay Avinash, Chethana R. Murthy",
  title: TITLE,
  styles: { default: { document: { run: { font: FONT, size: 20 } } } },
  numbering: { config: [{ reference: "bul", levels: [{ level: 0, format: LevelFormat.BULLET, text: "•", alignment: AlignmentType.LEFT,
    style: { paragraph: { indent: { left: 288, hanging: 216 } } } }] }] },
  sections: [
    { properties: { page }, children: head },
    { properties: { page, type: SectionType.CONTINUOUS, column: { count: 2, space: 360, equalWidth: true } }, children: B },
    { properties: { page, type: SectionType.CONTINUOUS }, children: [new Paragraph({ children: [] })] },
  ],
});
Packer.toBuffer(doc).then((buf) => { fs.writeFileSync(OUT, buf); console.log("wrote", OUT, buf.length); });
