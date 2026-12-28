// Builds the EL report for "Scalable Tool Retrieval for LLM Agents" in the RVCE report format.
const fs = require("fs");
const path = require("path");
const {
  Document, Packer, Paragraph, TextRun, ImageRun, Header, Footer, AlignmentType, PageNumber, TabStopType,
  Table, TableRow, TableCell, WidthType, BorderStyle, ShadingType, LevelFormat, HighlightColor,
  HorizontalPositionRelativeFrom, VerticalPositionRelativeFrom, HorizontalPositionAlign, VerticalPositionAlign,
  TextWrappingType, VerticalAlign,
} = require("docx");

const IMG = path.join(__dirname, "img");
const FIG = process.argv[2]; // results/figures
const OUT = process.argv[3];

const PT = 12700; // EMU per point
const TITLE = "Scalable Tool Retrieval for LLM Agents: Dynamic Tool Discovery over 500 MCP Tools";
const RED = "FF0000";
const FONT = "Times New Roman";

function pngSize(file) {
  const b = fs.readFileSync(file);
  return { w: b.readUInt32BE(16), h: b.readUInt32BE(20) };
}
const img = (f) => fs.readFileSync(f);

// ------------------------------------------------------------------ text helpers
// Inline markup: **bold**, `code`, ^^placeholder^^ (yellow highlight)
function runs(text, base = {}) {
  const out = [];
  const re = /(\*\*[^*]+\*\*|`[^`]+`|\^\^[^^]+\^\^)/g;
  let last = 0, m;
  while ((m = re.exec(text))) {
    if (m.index > last) out.push(new TextRun({ text: text.slice(last, m.index), font: FONT, size: 24, ...base }));
    const t = m[0];
    if (t.startsWith("**")) out.push(new TextRun({ text: t.slice(2, -2), font: FONT, size: 24, ...base, bold: true }));
    else if (t.startsWith("`")) out.push(new TextRun({ text: t.slice(1, -1), font: "Courier New", size: 21, ...base }));
    else out.push(new TextRun({ text: t.slice(2, -2), font: FONT, size: 24, ...base, highlight: HighlightColor.YELLOW }));
    last = m.index + t.length;
  }
  if (last < text.length) out.push(new TextRun({ text: text.slice(last), font: FONT, size: 24, ...base }));
  return out;
}
const P = (text, opts = {}) => new Paragraph({
  children: runs(text, opts.run || {}), alignment: opts.align ?? AlignmentType.JUSTIFIED,
  spacing: { after: opts.after ?? 200, before: opts.before ?? 0, line: opts.line ?? 276 },
  pageBreakBefore: opts.pageBreak || false, keepNext: opts.keepNext || false, indent: opts.indent,
});
const C = (text, opts = {}) => P(text, { ...opts, align: AlignmentType.CENTER });
const blank = (after = 0) => new Paragraph({ children: [new TextRun({ text: "", font: FONT, size: 24 })], spacing: { after } });
const H2 = (text) => new Paragraph({ children: [new TextRun({ text, font: FONT, size: 24, bold: true })], spacing: { before: 200, after: 160 }, keepNext: true });
const bullets = (items) => items.map((t) => new Paragraph({
  children: runs(t), numbering: { reference: "bul", level: 0 }, alignment: AlignmentType.JUSTIFIED, spacing: { after: 120, line: 276 },
}));
function chapter(num, title) {
  return [
    new Paragraph({ children: [new TextRun({ text: `CHAPTER ${num}`, font: FONT, size: 24, bold: true })], alignment: AlignmentType.CENTER, pageBreakBefore: true, spacing: { before: 240, after: 240 } }),
    new Paragraph({ children: [new TextRun({ text: title, font: FONT, size: 24, bold: true })], spacing: { after: 200 }, keepNext: true }),
  ];
}
function figure(file, widthIn, caption) {
  const { w, h } = pngSize(file);
  const width = widthIn * 96, height = width * h / w;
  return [
    new Paragraph({ children: [new ImageRun({ type: "png", data: img(file), transformation: { width, height } })], alignment: AlignmentType.CENTER, spacing: { before: 120, after: 80 }, keepNext: true }),
    new Paragraph({ children: [new TextRun({ text: caption, font: FONT, size: 22 })], alignment: AlignmentType.CENTER, spacing: { after: 240 } }),
  ];
}
// Table: rows[0] is the header row; widths in inches (sum 6.5 or less)
function table(rows, widthsIn, caption, opts = {}) {
  const tw = widthsIn.map((x) => Math.round(x * 1440));
  const total = tw.reduce((a, b) => a + b, 0);
  const border = { style: BorderStyle.SINGLE, size: 4, color: "FFFFFF" };
  const t = new Table({
    width: { size: total, type: WidthType.DXA }, columnWidths: tw, alignment: AlignmentType.CENTER,
    rows: rows.map((r, i) => new TableRow({
      tableHeader: i === 0, cantSplit: true,
      children: r.map((cell, j) => new TableCell({
        width: { size: tw[j], type: WidthType.DXA }, verticalAlign: VerticalAlign.CENTER,
        shading: { type: ShadingType.CLEAR, color: "auto", fill: i === 0 ? "C9C9C9" : (i % 2 ? "EDEDED" : "E0E0E0") },
        borders: { top: border, bottom: border, left: border, right: border },
        margins: { top: 50, bottom: 50, left: 80, right: 80 },
        children: [new Paragraph({ keepNext: true, alignment: j === 0 && opts.leftFirst ? AlignmentType.LEFT : AlignmentType.CENTER, children: runs(String(cell), { size: opts.size || 20, bold: i === 0 }) })],
      })),
    })),
  });
  const out = [t];
  if (caption) out.push(new Paragraph({ children: [new TextRun({ text: caption, font: FONT, size: 20 })], alignment: AlignmentType.CENTER, spacing: { before: 100, after: 240 } }));
  return out;
}

// ------------------------------------------------------------------ page furniture
const watermark = () => new Paragraph({ children: [new ImageRun({
  type: "png", data: img(path.join(IMG, "p0_0_x6.png")), transformation: { width: 300, height: 300 },
  floating: { horizontalPosition: { relative: HorizontalPositionRelativeFrom.PAGE, align: HorizontalPositionAlign.CENTER },
              verticalPosition: { relative: VerticalPositionRelativeFrom.PAGE, offset: 278 * PT },
              behindDocument: true, wrap: { type: TextWrappingType.NONE } },
})] });
const trustFooter = () => new Paragraph({ children: [new ImageRun({
  type: "png", data: img(path.join(IMG, "p0_2_x15.png")), transformation: { width: 720, height: 720 * 138 / 2048 },
  floating: { horizontalPosition: { relative: HorizontalPositionRelativeFrom.PAGE, offset: 39 * PT },
              verticalPosition: { relative: VerticalPositionRelativeFrom.PAGE, offset: 737 * PT },
              allowOverlap: true, wrap: { type: TextWrappingType.NONE } },
})] });
const floatingAt = (file, x, y, w, h) => new ImageRun({
  type: "png", data: img(file), transformation: { width: w * 4 / 3, height: h * 4 / 3 },
  floating: { horizontalPosition: { relative: HorizontalPositionRelativeFrom.PAGE, offset: x * PT },
              verticalPosition: { relative: VerticalPositionRelativeFrom.PAGE, offset: y * PT },
              allowOverlap: true, wrap: { type: TextWrappingType.NONE } },
});

const frontHeader = new Header({ children: [watermark()] });
const frontFooter = new Footer({ children: [trustFooter()] });
const bodyHeader = new Header({ children: [
  watermark(),
  new Paragraph({ alignment: AlignmentType.CENTER, border: { bottom: { style: BorderStyle.SINGLE, size: 6, color: "000000", space: 4 } },
    children: [new TextRun({ text: TITLE, font: "Calibri", size: 18, color: RED })] }),
] });
const bodyFooter = new Footer({ children: [new Paragraph({
  border: { top: { style: BorderStyle.SINGLE, size: 6, color: "000000", space: 4 } },
  tabStops: [{ type: TabStopType.CENTER, position: 4680 }, { type: TabStopType.RIGHT, position: 9360 }],
  children: [
    new TextRun({ text: "Dept of Computer Science", font: "Arial", size: 20 }),
    new TextRun({ text: "\t2025-26\t", font: "Arial", size: 20 }),
    new TextRun({ children: [PageNumber.CURRENT], font: "Arial", size: 20 }),
  ],
})] });

// ------------------------------------------------------------------ front matter
const students = [["Aditya Sridhar", "1RV24CS018"], ["Akshay Avinash", "1RV24CS027"]];
const front = [];
// Cover
front.push(new Paragraph({ children: [floatingAt(path.join(IMG, "p0_1_x14.png"), 72, 43, 481, 481 * 253 / 1669)], spacing: { after: 0 } }));
front.push(C("**DEPARTMENT OF COMPUTER SCIENCE AND ENGINEERING**", { before: 760, after: 300, run: { size: 28 } }));
for (const line of ["Scalable Tool Retrieval for LLM Agents:", "Dynamic Tool Discovery over 500 MCP Tools"]) {
  front.push(new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 60 }, children: [new TextRun({ text: line, font: "Calibri", size: 36, color: RED })] }));
}
front.push(C("^^[Course Name – Course Code]^^", { before: 160, after: 120, run: { bold: true } }));
front.push(C("**Experiential Learning (Lab)**", { after: 40 }));
front.push(C("**REPORT**", { after: 120 }));
front.push(C("Submitted by", { run: { italics: true }, after: 160 }));
front.push(new Table({
  width: { size: 5200, type: WidthType.DXA }, columnWidths: [2600, 2600], alignment: AlignmentType.CENTER,
  borders: { top: { style: BorderStyle.NONE }, bottom: { style: BorderStyle.NONE }, left: { style: BorderStyle.NONE }, right: { style: BorderStyle.NONE }, insideHorizontal: { style: BorderStyle.NONE }, insideVertical: { style: BorderStyle.NONE } },
  rows: students.map(([n, u]) => new TableRow({ children: [n, u].map((t) => new TableCell({
    width: { size: 2600, type: WidthType.DXA },
    borders: { top: { style: BorderStyle.NONE }, bottom: { style: BorderStyle.NONE }, left: { style: BorderStyle.NONE }, right: { style: BorderStyle.NONE } },
    children: [new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 100 }, children: [new TextRun({ text: t, font: FONT, size: 24, bold: true, color: RED })] })],
  })) })),
}));
front.push(C("Under the guidance of", { run: { italics: true }, before: 200, after: 140 }));
front.push(C("**Dr. Chethana R. Murthy**", { after: 140 }));
front.push(C("^^[Designation]^^", { after: 140 }));
front.push(C("Department of CSE", { after: 480 }));
front.push(C("In partial fulfilment for the award of degree of", { run: { italics: true }, after: 160 }));
front.push(C("**Bachelor of Engineering**", { after: 160, run: { size: 26 } }));
front.push(C("in", { after: 160 }));
front.push(C("**Department of Computer Science and Engineering**", { after: 160, run: { size: 26 } }));
front.push(C("**2025-2026**", { after: 0 }));

// Certificate
const certLogo = () => floatingAt(path.join(IMG, "cert_logo.png"), 136, 43, 353, 353 * 601 / 1472);
front.push(new Paragraph({ pageBreakBefore: true, children: [certLogo()] }));
front.push(C("**CERTIFICATE**", { before: 2200, after: 300, run: { size: 32 } }));
front.push(new Paragraph({ alignment: AlignmentType.JUSTIFIED, spacing: { after: 300, line: 360 }, children: [
  ...runs("Certified that the project work titled "),
  new TextRun({ text: "Scalable Tool Retrieval for LLM Agents: Dynamic Tool Discovery over 500 MCP Tools", font: FONT, size: 24, bold: true, italics: true }),
  ...runs(" is carried out by **Aditya Sridhar (1RV24CS018)** and **Akshay Avinash (1RV24CS027)** who are bonafide students of RV College of Engineering, Bengaluru, in partial fulfilment for the award of degree of **Bachelor of Engineering in Computer Science and Engineering (CSE)** of the **Visvesvaraya Technological University**, Belagavi during the academic year 2025-2026. It is certified that all corrections/suggestions indicated for the Internal Assessment have been incorporated in the report deposited in the departmental library. The report has been approved as it satisfies the academic requirements in respect of experiential learning work prescribed by the institution for the said degree."),
] }));
front.push(new Paragraph({ spacing: { before: 600, after: 0 }, tabStops: [{ type: TabStopType.RIGHT, position: 9360 }], children: runs("**Signature of Guide\tSignature of Head of the Department /**") }));
front.push(new Paragraph({ spacing: { after: 600 }, tabStops: [{ type: TabStopType.RIGHT, position: 9360 }], children: runs("**Guide Name: Dr. Chethana R. Murthy\tProgram Coordinator**") }));
front.push(C("**External Viva**", { after: 300 }));
front.push(new Paragraph({ spacing: { after: 300 }, tabStops: [{ type: TabStopType.LEFT, position: 6300 }], indent: { left: 700 }, children: runs("**Name of Examiners\tSignature with Date**") }));
front.push(P("**1**", { after: 300 }));
front.push(P("**2**", { after: 0 }));

// Declaration
front.push(new Paragraph({ pageBreakBefore: true, children: [certLogo()] }));
front.push(C("**DECLARATION**", { before: 2200, after: 300, run: { size: 32 } }));
front.push(new Paragraph({ alignment: AlignmentType.JUSTIFIED, spacing: { after: 300, line: 360 }, children: [
  ...runs("We, **Aditya Sridhar** and **Akshay Avinash**, students of ^^[Semester]^^ semester B.E., department of Computer Science and Engineering, RV College of Engineering, Bengaluru, hereby declare that Experiential Learning (Lab) titled "),
  new TextRun({ text: "Scalable Tool Retrieval for LLM Agents: Dynamic Tool Discovery over 500 MCP Tools", font: FONT, size: 24, bold: true, italics: true }),
  ...runs(" has been carried out by us and submitted in partial fulfilment for the award of degree of **Bachelor of Engineering** in **Computer Science and Engineering (CSE)** during the academic year 2025-26."),
] }));
front.push(P("We also declare that any Intellectual Property Rights generated out of this project carried out at RVCE will be the property of RV College of Engineering®, Bengaluru and we will be one of the authors of the same.", { line: 360, after: 300 }));
front.push(P("Place: Bengaluru", { after: 300 }));
front.push(P("Date:", { after: 300 }));
front.push(new Paragraph({ spacing: { after: 200 }, tabStops: [{ type: TabStopType.LEFT, position: 6600 }], indent: { left: 900 }, children: runs("**Name\tSignature**") }));
front.push(P("1. Aditya Sridhar (1RV24CS018)", { after: 160 }));
front.push(P("2. Akshay Avinash (1RV24CS027)", { after: 0 }));

// Abstract
front.push(new Paragraph({ pageBreakBefore: true, alignment: AlignmentType.CENTER, spacing: { before: 240, after: 300 }, children: [new TextRun({ text: "ABSTRACT", font: FONT, size: 24, bold: true, smallCaps: true })] }));
const abs = [
  "Large language model (LLM) agents act on the world through tools, and the Model Context Protocol (MCP) has made it easy to expose hundreds of them. The usual way to give an agent access is to place the full schema of every tool in its prompt. This does not scale: the prompt grows linearly with the number of tools, OpenAI-compatible providers accept at most 128 tools per request, and look-alike tools are easily confused. The objective of this project is to let an agent work with a large tool collection while only ever seeing the few tools that matter for the current request.",
  "The proposed approach treats tool selection as a retrieval problem. A Registry MCP server exposes two meta-tools, search_tools and load_tool; the agent starts with only these, describes the capability it needs, and loads the best match on demand. Behind the registry, a hybrid pipeline combines BM25 keyword search with dense embeddings (bge-base and e5-base) over tool descriptions enriched with synthetic example queries, fuses the rankings with Reciprocal Rank Fusion and reranks the top candidates with a cross-encoder, with optional query decomposition and a confidence-based fallback. The system is implemented in Python with FastMCP, sentence-transformers, FAISS and FastAPI, with a React web application for side-by-side comparison; agents are run on the Groq API (qwen3.8-27b). It is evaluated on a 500-tool corpus (66 executable tools on nine sandboxed MCP servers plus 434 realistic distractors) and 120 labelled queries over nested tool sets of 10 to 500 tools.",
  "At 500 tools the tool schemas take 46,490 prompt tokens for the all-tools baseline but only 581 tokens for the retrieval agent, a 98.4% reduction, and the retrieval agent's tool context stays within 2% of its size at 10 tools. The best Recall@5 at 500 tools on the test split is 0.770 (0.841 when only the top 10 candidates are reranked), compared with 0.490 for BM25 and 0.688 for dense retrieval alone. In end-to-end runs the baseline could not be executed at 500 tools because the request exceeded the provider's tool limit, whereas the retrieval agent chose the correct tool for every evaluated query at 10, 50 and 500 tools with an almost constant prompt of about 4,000 tokens; this agent evaluation used four queries per setting. The search_tools p95 latency is 64 ms on CPU without reranking and 82 ms on GPU with reranking.",
  "In conclusion, retrieval-based tool discovery makes an agent's prompt size independent of the number of available tools and lets agents use tool collections beyond provider limits, through a standard MCP server that any MCP client can use. Future work will focus on improving retrieval accuracy at the largest scale, training rerankers on tool data and running larger end-to-end evaluations.",
];
abs.forEach((t) => front.push(P(t, { line: 264, after: 220 })));

// Table of contents (page numbers refer to the body pagination)
const tocLine = (text, page, opts = {}) => new Paragraph({
  tabStops: [{ type: TabStopType.RIGHT, position: 9360 }], spacing: { after: opts.after ?? 0, before: opts.before ?? 0 }, indent: opts.indent ? { left: 240 } : undefined, keepNext: true,
  children: [new TextRun({ text, font: FONT, size: 24, bold: !!opts.bold }), ...(page ? [new TextRun({ text: `\t${page}`, font: FONT, size: 20 })] : [])],
});
front.push(new Paragraph({ pageBreakBefore: true, alignment: AlignmentType.CENTER, spacing: { before: 240, after: 400 }, children: [new TextRun({ text: "TABLE OF CONTENTS", font: FONT, size: 24, bold: true, smallCaps: true })] }));
front.push(tocLine("Abstract", "", { bold: true, after: 360 }));
const TOC = [
  ["Chapter 1: Introduction", "@ch1", ["1.1 Overview of the Problem Statement", "1.2 Significance of the Problem", "1.3 Objectives of the Proposed Solution"]],
  ["Chapter 2: Solution Design", "@ch2", ["2.1 Overall System Design and Architecture", "2.2 Data Structures and Operations Used", "2.3 Flow Chart of the Proposed System", "2.4 Description of the Flow Chart"]],
  ["Chapter 3: Implementation Details", "@ch3", ["3.1 Implementation Approach", "3.2 Modular Design and Code Organization", "3.3 Coding Best Practices and Maintainability"]],
  ["Chapter 4: Results and Discussion", "@ch4", ["4.1 Execution Results and Validation", "4.2 Handling of Edge and Special Cases", "4.3 Comparative Analysis with Alternative Approaches", "4.4 Discussion and Scope for Improvements"]],
  ["Chapter 5: Conclusion and Future Scope", "@ch5", ["5.1 Summary of Findings", "5.2 Real-World Applicability", "5.3 Future Enhancements and Innovations"]],
];
const pages = JSON.parse(process.env.TOC_PAGES || "{}");
for (const [ch, key, subs] of TOC) {
  front.push(tocLine(ch, pages[key] ? `Page ${pages[key]}` : "Page", { bold: true }));
  subs.forEach((s, i) => front.push(tocLine(s, "", { indent: true, after: i === subs.length - 1 ? 300 : 0 })));
}
front.push(tocLine("References", pages["@ref"] ? `Page ${pages["@ref"]}` : "Page", { bold: true, after: 300 }));
front.push(tocLine("Appendix", "", { bold: true }));
front.push(tocLine("A. Draft Research Paper", "", { indent: true }));
front.push(tocLine("B. Plagiarism Report", "", { indent: true }));

// ------------------------------------------------------------------ body
const B = [];
// Chapter 1
B.push(...chapter(1, "INTRODUCTION"));
B.push(H2("1.1 Overview of the Problem Statement"));
B.push(P("Large language models are no longer used only to answer questions; they increasingly act as agents that read files, query databases, send emails and call web services. They do this through tool calling: the model is given a list of functions, each described by a name, a natural-language description and a JSON Schema for its parameters, and it responds with a structured call that the application executes [1], [2], [4]. The Model Context Protocol (MCP) standardises this arrangement. Tools are published by MCP servers and consumed by MCP clients, so a single assistant can be connected to servers for the file system, GitHub, e-mail, calendars and databases at the same time [5]. As more servers are connected, the number of available tools quickly reaches the hundreds."));
B.push(P("The common practice is to send the schema of every available tool with every request to the model. This works for a handful of tools but breaks down as the collection grows. First, cost and context: in our corpus a tool schema takes about 93 tokens on average, so 500 tools add roughly 46,000 tokens to every model call before the user's question is even read. Second, hard limits: OpenAI-compatible APIs, including Groq, accept at most 128 tools in one request, so beyond that size the request is simply rejected. Third, accuracy: the more look-alike tools the model sees, such as `send_email` and `send_email_draft`, the easier it is to call the wrong one."));
B.push(P("The problem addressed in this project is therefore: how can an LLM agent use a large and growing collection of MCP tools while keeping its prompt small and constant, without losing the ability to choose the right tool? Our answer is to treat tool selection as an information-retrieval problem. Instead of seeing every tool, the agent searches a tool registry, loads only the tools it needs, and calls them through the same protocol."));
B.push(H2("1.2 Significance of the Problem"));
B.push(P("The number of publicly available MCP servers is growing quickly, and assistants for students, developers and enterprises are expected to connect to many services at once. Every token spent on tool schemas costs money and adds latency, and it also takes space away from the conversation history, documents and reasoning that the model needs. On smaller or locally hosted models with limited context windows, a large tool list can crowd out the task entirely. The 128-tool cap of popular APIs means that the naive approach is not just inefficient at scale, it is impossible."));
B.push(P("A retrieval-based approach makes the prompt size independent of the number of tools. New tools can be added by indexing their descriptions, without changing prompts or client code, and because the registry is itself a standard MCP server, existing MCP clients can use it unchanged. Equally important is measurement. Demonstrations of tool retrieval rarely show how accuracy degrades as the collection grows or how often look-alike tools are confused. This project therefore places as much emphasis on a reproducible evaluation harness, with nested tool sets from 10 to 500 tools, as on the retrieval system itself."));
B.push(H2("1.3 Objectives of the Proposed Solution"));
B.push(P("The primary objective is to let an LLM agent work with hundreds of MCP tools through on-demand retrieval, and to measure the benefit rigorously against the all-tools approach. To achieve this, the project aims to:", { after: 120 }));
B.push(...bullets([
  "Build a realistic 500-tool corpus that combines executable MCP servers with registry-style tool definitions and deliberately confusable near-duplicates, together with 120 labelled queries covering single-tool, multi-tool and ambiguous requests",
  "Design a hybrid retrieval pipeline (BM25, dense embeddings, Reciprocal Rank Fusion, cross-encoder reranking and synthetic query expansion) that finds the right tool for a natural-language request",
  "Expose retrieval through a standards-compliant Registry MCP server with two meta-tools, search_tools and load_tool, that proxies calls to the owning tool servers",
  "Implement a dynamic agent that starts with only the two meta-tools and compare it with an all-tools baseline under identical conditions",
  "Meet measurable targets: Recall@5 of at least 0.85 at 500 tools, at least 80% prompt-token reduction at 500 tools, search_tools p95 latency below 100 ms without reranking and below 500 ms with reranking, and a retrieval tool context that stays within ±20% of its size at 10 tools",
  "Provide an evaluation harness and an interactive web application for reproducible, side-by-side comparison",
]));
B.push(P("By fulfilling these objectives, the project establishes whether retrieval-based tool discovery is a practical replacement for placing every tool in the prompt, and where its limits lie.", { before: 120 }));

// Chapter 2
B.push(...chapter(2, "SOLUTION DESIGN"));
B.push(H2("2.1 Overall System Design and Architecture"));
B.push(P("The system is designed as a retrieval layer that sits between an LLM agent and a large collection of MCP tool servers. Instead of connecting the agent directly to every tool, the agent is connected to a single Registry MCP server. The registry decides which tools the agent can see at any moment, based on what the agent asks for. Figure 2.1 shows the five layers of the design and the two supporting components."));
B.push(...figure(path.join(IMG, "fig_architecture.png"), 6.2, "Figure 2.1: Layered Architecture of the Tool Retrieval System"));
B.push(P("At the foundation, the **tool layer** holds the 500-tool corpus. Sixty-six tools are executable: 27 on four custom FastMCP servers (timetable, notes, tasks and weather-currency) and 39 on Python ports of five open-source MCP servers (filesystem, GitHub, fetch, SQLite and Gmail). All of them run against a sandbox so that evaluation never touches real accounts. The remaining 434 tools are realistic definitions from registry and ToolBench-style sources and synthetic distractors, including 24 hand-made near-duplicates of real tools. The **indexing layer** builds a BM25 index over each tool's name, description and parameter names, and FAISS vector indexes over its embeddings. Each tool is enriched with three to five synthetic example requests, which help paraphrased queries match."));
B.push(P("The **retrieval pipeline** runs BM25 and dense search in parallel, fuses their rankings with Reciprocal Rank Fusion (RRF) [10] and reranks the best candidates with a cross-encoder [11]. Optional stages split multi-tool requests into subtasks and reformulate low-confidence queries. The **Registry MCP server** wraps the pipeline behind two meta-tools. `search_tools(query, k)` returns the top-k tools with a short description and score, and `load_tool(name)` makes a tool callable by adding its schema to the server's tool list and emitting the MCP `tools/list_changed` notification; calls to loaded tools are proxied to the owning server. Finally, the **agent layer** contains the dynamic agent, which starts with only the two meta-tools, and the all-tools baseline used for comparison."));
B.push(P("Two components support the design. The evaluation harness runs every configuration over nested tool sets and computes retrieval and agent metrics. The web application, a React front end on a FastAPI back end, runs one query through both agents side by side. The registry speaks MCP over stdio or HTTP, so it can also be plugged into any MCP client, for example Claude Desktop."));
B.push(H2("2.2 Data Structures and Operations Used"));
B.push(P("Each tool is stored as a JSON record validated against a JSON Schema: a unique identifier of the form `server.name`, a description, an input schema in JSON Schema format, tags, its source (custom, open-source, registry or synthetic), a mock flag and its synthetic example queries (four per tool on average). Each query record holds the request text, the list of ground-truth tools, its type (single, multi or ambiguous), its split (dev or test) and the expected arguments. A separate list of 37 hard-negative pairs records tools that are known to be confusable, such as `send_email` and `send_email_draft`."));
B.push(P("For keyword search, the BM25 index [6] is an inverted index over tokenised tool text, where identifiers are split on snake_case and camelCase so that `get_tasks_due` matches \"tasks due\". For semantic search, each tool is encoded into a normalised 768-dimensional vector with sentence-transformers [14] and stored in a FAISS `IndexFlatIP` index [13], where the inner product equals cosine similarity. With expansion enabled, every synthetic query becomes its own vector and a tool's score is the maximum over its vectors. Each retriever produces a ranked list; RRF combines the lists by summing 1 / (k + rank) for every tool, and the cross-encoder then rescores the top candidates jointly with the query."));
B.push(P("The registry keeps a dictionary of loaded tools (name to schema), the current scope of tools that may be searched, and a search log with per-ranker scores that the web application displays. Agent runs produce a trace: an ordered list of call records with arguments, results, validity and timing, plus token counts. For evaluation, tool sets are built from one seeded random permutation of the corpus: the N-tool set for a query is its ground-truth tools plus the first N − |ground truth| other tools of the permutation. The sets are therefore nested (the 10-tool set is contained in the 50-tool set, and so on), always contain the correct answer, and larger sets only add distractors."));
B.push(H2("2.3 Flow Chart of the Proposed System"));
B.push(P("The flow of a request through the system begins with the user's message reaching the agent and ends with a final answer. In between, the agent may loop several times through search, load and call steps, once for each action the request requires. Decision points handle low-confidence searches and failed tool calls, and each loop returns control to the language model so that it can decide what to do next. Figure 2.2 shows this flow."));
B.push(...figure(path.join(IMG, "fig_flowchart.png"), 5.4, "Figure 2.2: Flowchart of a Request through the Retrieval Agent"));
B.push(H2("2.4 Description of the Flow Chart"));
B.push(P("The process begins when the agent receives the user's request together with a short system prompt that explains the search, load and call procedure. At this point the model can see only `search_tools` and `load_tool`. If the request needs no tool, the model answers directly. Otherwise it calls `search_tools` with a plain-language description of the capability it needs, for example \"current weather in a city\"."));
B.push(P("The registry passes the query to the retrieval pipeline. BM25 and dense search each return their best candidates, RRF merges the two rankings, and the cross-encoder reranks the top of the merged list. If the confidence of the best result is below a threshold tuned on the dev split, the query is reformulated once and retried with twice as many results. The registry then returns the top-k tools with their names, servers, short descriptions and scores."));
B.push(P("The model reads the descriptions, which is where similar tools are distinguished, and calls `load_tool` with the best match. The registry adds the tool's full schema to its tool list and notifies the client, so on its next step the model can call the tool directly. The call is proxied to the owning MCP server and executed in the sandbox. If the call fails, the registry widens the next search and the agent is told to search again with different words; this lets the agent recover from choosing a wrong tool. The result is appended to the conversation and control returns to the model, which either continues with the next action of a multi-step request or writes the final answer."));
B.push(P("The baseline agent follows a much shorter path: it receives all N tool schemas in the prompt and calls the chosen tool directly. Both agents use the same model, the same tool servers and the same sandbox, so any difference in the results comes from how tools are exposed."));

// Chapter 3
B.push(...chapter(3, "IMPLEMENTATION DETAILS"));
B.push(H2("3.1 Implementation Approach"));
B.push(P("The system is implemented in Python (3.11 or later, developed on 3.13) because of its mature ecosystem for information retrieval, machine learning and protocol tooling. Tool servers and the registry are built with FastMCP from the official `mcp` package. Keyword retrieval uses `rank_bm25`; dense retrieval uses sentence-transformers with `BAAI/bge-base-en-v1.5` [8] and `intfloat/e5-base-v2` [9] and FAISS for vector search; reranking uses the `BAAI/bge-reranker-base` cross-encoder. The web application uses FastAPI on the back end and React with Vite and Tailwind CSS on the front end."));
B.push(P("Every experiment is described by a YAML configuration that inherits from a shared default file, so retrievers, fusion parameters, reranking depth, expansion, decomposition, fallback and the LLM backend can be switched without code changes; 28 configurations are defined. The language model sits behind a common interface with four backends: the Groq API (or any OpenAI-compatible endpoint), Ollama, local Hugging Face models and a deterministic mock used for tests. All model responses are cached on disk, which makes repeated runs free and reproducible under the API's rate limits."));
B.push(P("The executable tools run against a sandbox: a dedicated folder with seed files, a small SQLite database of student records, and JSON stores for notes, tasks, calendar, e-mail and GitHub data. GitHub, Gmail and fetch are mocked so that nothing leaves the machine, the file-system tools cannot reach outside the sandbox, and the reference date is fixed so that results are repeatable. The sandbox is reset before every evaluation query and every web-application run."));
B.push(H2("3.2 Modular Design and Code Organization"));
B.push(P("The code is organised into packages with a single responsibility each:", { after: 120 }));
B.push(...bullets([
  "**servers/**: four custom FastMCP servers and Python ports of the filesystem, GitHub, fetch, SQLite and Gmail servers, with shared sandbox state handling",
  "**retrieval/**: `bm25.py`, `dense.py`, `fusion.py` (RRF), `rerank.py`, `expand.py` (synthetic queries), `decompose.py` and `pipeline.py`, which composes the stages from a configuration",
  "**registry/**: the Registry MCP server with search_tools, load_tool, call proxying and stdio and HTTP transports, plus an in-process adapter for fast evaluation",
  "**agents/**: LLM backends with disk caching, MCP client helpers, the baseline agent and the dynamic agent",
  "**eval/**: metrics, nested subsets, retrieval, agent and token evaluation, report and plot generation",
  "**scripts/**: corpus building, query generation and verification, tool expansion, index building, dev-split tuning and the experiment runner",
  "**api/** and **web/**: the FastAPI back end and the React front end of the comparison application",
  "**tests/**: 45 automated tests covering metrics, fusion, data validation, tool servers, the registry and both agents over real MCP sessions, the web API and tool-call repair",
]));
B.push(P("This separation makes each stage independently testable and replaceable. For example, an ablation simply disables one stage in the configuration, and a new LLM provider only needs to implement one `chat` method.", { before: 120 }));
B.push(H2("3.3 Coding Best Practices and Maintainability"));
B.push(P("Configuration is kept out of the code: experiment settings live in YAML files and secrets such as the Groq API key live in a git-ignored `.env` file. Data files are validated against JSON Schemas before use, and type hints are used throughout the Python code. To keep the evaluation honest, all tuning (fusion constant, candidate depth, reranking depth and fallback threshold) is done on the 36-query dev split only, and the 84-query test split is reserved for reporting."));
B.push(P("Every run writes its configuration, per-query rows, aggregate metrics and the git commit hash to its own folder and logs to MLflow, so any number in this report can be traced back to the run that produced it. Expected failures are recorded as findings rather than crashes; for example, a baseline request that exceeds the provider's limits is logged as a context overflow. Errors from the model provider are handled explicitly. Rate-limit responses are retried with back-off, and malformed tool calls rejected by the provider are repaired or resampled, as described in Section 4.2. The test suite runs with the mock LLM, so it needs no API key or network access."));

// Chapter 4
B.push(...chapter(4, "RESULTS AND DISCUSSION"));
B.push(H2("4.1 Execution Results and Validation"));
B.push(P("The system was evaluated on the 500-tool corpus with the labelled query set, over nested tool sets of 10, 50, 100, 200 and 500 tools. Table 4.1 summarises the setup."));
B.push(...table([
  ["Item", "Setting"],
  ["Tool corpus", "500 tools: 27 custom, 39 open-source, 175 registry, 259 synthetic"],
  ["Executable tools", "66 on 9 sandboxed MCP servers"],
  ["Labelled queries", "120 (72 single, 30 multi-tool, 18 ambiguous)"],
  ["Splits", "dev 36 (tuning only), test 84 (reported)"],
  ["Tool counts", "10, 50, 100, 200, 500 (nested)"],
  ["Agent LLM", "qwen3.8-27b on the Groq API, temperature 0"],
  ["Hardware", "Laptop with an 8 GB NVIDIA GPU (CPU and CUDA measured)"],
], [1.8, 4.4], "Table 4.1: Evaluation Setup", { leftFirst: true }));
B.push(P("**Retrieval accuracy.** Table 4.2 shows Recall@5, the fraction of ground-truth tools that appear in the top five results, on the test split as the tool collection grows. Every configuration loses accuracy as distractors are added, but the hybrid configurations lose it much more slowly than BM25 alone. At 500 tools, BM25 reaches 0.490 and dense retrieval with bge 0.688, while the full hybrid pipeline with expansion reaches 0.752, the fallback variant 0.764 and the best configuration 0.770. Figure 4.1 plots the same trend."));
B.push(...table([
  ["Configuration", "10", "50", "100", "200", "500"],
  ["BM25", "0.722", "0.698", "0.661", "0.601", "0.490"],
  ["Dense (bge)", "0.984", "0.907", "0.819", "0.754", "0.688"],
  ["Hybrid RRF", "0.984", "0.925", "0.841", "0.748", "0.669"],
  ["Hybrid + rerank", "0.964", "0.925", "0.865", "0.841", "0.722"],
  ["Hybrid + rerank + expansion", "0.964", "0.913", "0.889", "0.823", "0.752"],
  ["  … + fallback", "0.964", "0.913", "0.865", "0.812", "0.764"],
  ["  … without dense (best)", "0.929", "0.925", "0.895", "0.859", "0.770"],
], [2.5, 0.8, 0.8, 0.8, 0.8, 0.8], "Table 4.2: Recall@5 on the Test Split vs Number of Tools", { leftFirst: true }));
B.push(...figure(path.join(FIG, "scaling_retrieval.png"), 5.6, "Figure 4.1: Retrieval Recall@5 as the Tool Collection Grows"));
B.push(P("**Prompt size.** Table 4.3 compares the tokens spent on tool schemas in one prompt, measured with the model's tokenizer. The baseline grows linearly, from 905 tokens at 10 tools to 46,490 tokens at 500 tools. The retrieval agent's tool context stays at about 580 tokens regardless of the collection size, because it only ever sees the two meta-tools and the few tools it loads. At 500 tools this is a 98.4% reduction, well above the 80% target, and the retrieval context varies by only +1.0% to +1.7% from its size at 10 tools (target ±20%). Figure 4.2 shows the two curves."));
B.push(...table([
  ["Tools (N)", "Baseline tool tokens", "Retrieval tool tokens", "Reduction"],
  ["10", "905", "575", "27.0%"],
  ["50", "4,631", "584", "84.5%"],
  ["100", "9,218", "585", "92.2%"],
  ["200", "18,263", "584", "96.0%"],
  ["500", "46,490", "581", "98.4%"],
], [1.2, 1.8, 1.8, 1.2], "Table 4.3: Tool-Schema Tokens per Prompt"));
B.push(...figure(path.join(FIG, "token_scaling.png"), 5.4, "Figure 4.2: Tool-Context Prompt Size vs Number of Tools"));
B.push(P("**End-to-end agents.** Table 4.4 reports complete agent runs with the Groq model. Because of the free tier's daily limits, this evaluation used four test queries per tool count, so it should be read as a functional check rather than a precise accuracy estimate. Both agents chose the correct tool for every query at 10 and 50 tools. At 500 tools the baseline could not be run at all, because the request exceeded the provider's limit of 128 tools; the retrieval agent still chose correctly in every case. The retrieval agent's prompt stayed almost constant (3,991 to 4,073 tokens per query, summed over all model calls), while the baseline's grew from 2,592 to 10,059 tokens between 10 and 50 tools. At 10 tools the retrieval agent actually uses more tokens than the baseline, because it makes extra search and load calls; the crossover lies between 10 and 50 tools."));
B.push(...table([
  ["Tools (N)", "Baseline accuracy", "Baseline prompt tokens", "Retrieval accuracy", "Retrieval prompt tokens"],
  ["10", "4 / 4", "2,592", "4 / 4", "3,991"],
  ["50", "4 / 4", "10,059", "4 / 4", "4,049"],
  ["500", "0 / 4 (request rejected)", "—", "4 / 4", "4,073"],
], [0.9, 1.5, 1.35, 1.3, 1.45], "Table 4.4: End-to-End Agent Results (Groq qwen3.8-27b, 4 Test Queries per Setting)"));
B.push(P("Figure 4.3 shows the comparison application on a labelled test query at 30 tools. Both agents call the correct tool, `utility.get_current_weather`, but the baseline spends 2,874 tokens on tool schemas against 619 for the retrieval agent. The table at the bottom shows the retrieved top five with the score from each ranker: the correct tool is ranked first by both BM25 and dense search, and its close neighbour, the forecast tool, is ranked second."));
B.push(...figure(path.join(IMG, "webapp_run.png"), 6.3, "Figure 4.3: Web Application Comparing the Baseline and the Retrieval Agent"));
B.push(P("**Latency.** Table 4.5 reports the uncached latency of a search_tools call over all 500 tools. Hybrid retrieval without reranking meets the 100 ms budget on both CPU and GPU. With reranking, the GPU meets the 500 ms budget at 82 ms p95, but on CPU the cross-encoder takes 1.45 s at p95, so reranking needs a GPU or a smaller reranking depth to stay within budget."));
B.push(...table([
  ["Configuration", "Device", "p50 (ms)", "p95 (ms)", "Budget (ms)", "Met"],
  ["Hybrid RRF", "CPU", "52.4", "64.1", "100", "Yes"],
  ["Hybrid RRF", "GPU", "15.8", "19.9", "100", "Yes"],
  ["Hybrid + rerank", "CPU", "1,064.4", "1,448.7", "500", "No"],
  ["Hybrid + rerank", "GPU", "66.0", "82.1", "500", "Yes"],
], [1.7, 0.8, 1.0, 1.0, 1.1, 0.7], "Table 4.5: search_tools Latency at 500 Tools"));
B.push(H2("4.2 Handling of Edge and Special Cases"));
B.push(P("**Near-duplicate tools.** The corpus deliberately contains confusable pairs, such as sending an e-mail and saving a draft, or listing all tasks and listing tasks that are due. In the web application, a labelled query's tool set always includes its hard negatives, so these traps are present even in small demonstrations. An analysis of top-1 retrieval errors at 500 tools shows that the confusions are mostly between semantically adjacent tools, for example `timetable.find_free_slots` and `gcal.find_free_time`, and three of them are known near-duplicate pairs. The model can still separate such tools after retrieval, because it reads the full descriptions before loading one."));
B.push(P("**Ambiguous and multi-tool requests.** Ambiguous requests such as \"show me what's due this week\" accept any of several valid tools, and the metrics count any acceptable tool as correct. Multi-tool requests are handled by the agent searching once per action. An explicit query-decomposition stage was also implemented and evaluated, but it reduced multi-tool recall (see Section 4.4)."));
B.push(P("**Low confidence and failed calls.** When the best search score falls below a threshold tuned on the dev split, the query is reformulated and retried with twice as many results. This fallback triggered on 32% of test queries and raised Recall@5 at 500 tools from 0.752 to 0.764 and Recall@10 to 0.901. When a loaded tool's call fails, the registry widens the next search and the agent is prompted to search again, which lets it recover from loading the wrong tool."));
B.push(P("**Provider limits and malformed tool calls.** A baseline request that exceeds the provider's tool or token limit is recorded as a context overflow, which is a result in itself, rather than crashing the run. During testing we also found that the hosted model frequently produced malformed tool calls, for example writing `search_function` instead of `search_tools` or leaving out a parameter name, which the provider rejects outright. We added a strict repair step that maps such output to one of the offered tools only when the tool and every required argument can be recovered unambiguously, followed by up to three resamples; with this in place, a set of six test queries that had previously failed four times completed successfully in all six cases. The same handling applies to both agents."));
B.push(P("**Safety.** All writes stay inside the sandbox, the external services are mocked, and the 434 definition-only tools return a recorded acknowledgement instead of executing. An agent that chooses a wrong tool therefore cannot cause real side effects."));
B.push(H2("4.3 Comparative Analysis with Alternative Approaches"));
B.push(P("The retrieval agent was compared with the all-tools baseline and with single-retriever alternatives. Placing every tool in the prompt needs no retrieval and lets the model see everything, but its prompt grows linearly and it stops working entirely beyond 128 tools. A single retriever is cheap and simple, but at 500 tools BM25 alone finds the right tool in the top five only 49% of the time and dense retrieval alone 69% of the time. The hybrid pipeline raises this to 75–77% while keeping the prompt as small as any retrieval approach. Approaches that fine-tune a model for tool use, such as Toolformer, ToolLLM and Gorilla [1]–[3], are complementary; our method needs no training and works with any tool-calling model through MCP. Table 4.6 summarises the comparison."));
B.push(...table([
  ["Feature", "All tools in prompt", "Single retriever", "Hybrid retrieval (ours)"],
  ["Tool tokens per prompt at 500 tools", "46,490", "≈ 580", "≈ 580"],
  ["Works beyond 128 tools", "No", "Yes", "Yes"],
  ["Recall@5 at 500 tools", "n/a (all visible)", "0.490 (BM25) / 0.688 (dense)", "0.752 – 0.770"],
  ["LLM calls per tool used", "1", "3", "3"],
  ["Client changes needed", "None", "None (MCP)", "None (MCP)"],
], [2.0, 1.4, 1.6, 1.5], "Table 4.6: Comparison of Tool-Access Approaches", { leftFirst: true }));
B.push(P("The ablation study in Table 4.7 removes one component at a time from the full pipeline. Synthetic query expansion is the most valuable single component (removing it costs 0.030 Recall@5), and it helped every retriever: +0.169 for BM25, +0.087 for hybrid RRF and +0.030 for hybrid with reranking. Removing BM25 costs 0.012. Removing reranking changes accuracy little at the default depth but cuts latency by an order of magnitude, and, unexpectedly, removing the dense retriever improved Recall@5 slightly, to 0.770."));
B.push(...table([
  ["Configuration", "Recall@1", "Recall@5", "MRR", "p50 latency (ms)", "Δ Recall@5"],
  ["Full pipeline", "0.371", "0.752", "0.614", "38.9", "—"],
  ["without BM25", "0.383", "0.740", "0.608", "42.2", "−0.012"],
  ["without dense", "0.425", "0.770", "0.642", "37.9", "+0.018"],
  ["without rerank", "0.379", "0.756", "0.626", "3.1", "+0.004"],
  ["without expansion", "0.377", "0.722", "0.595", "43.1", "−0.030"],
], [1.8, 0.9, 0.9, 0.8, 1.2, 0.9], "Table 4.7: Ablation Study at 500 Tools (Test Split)", { leftFirst: true }));
B.push(P("The depth of reranking matters more than whether reranking is used at all. In a sweep at 500 tools (Figure 4.4), reranking only the top 10 fused candidates gave the highest Recall@5, 0.841, compared with 0.756 without reranking and 0.752 at the default depth of 30, at a median search latency of about 25 ms. A depth of 10 was also the value selected independently on the dev split."));
B.push(...figure(path.join(FIG, "rerank_tradeoff.png"), 5.0, "Figure 4.4: Reranking Depth vs Recall@5 and Latency at 500 Tools"));
B.push(H2("4.4 Discussion and Scope for Improvements"));
B.push(P("The results confirm the central claim: retrieval-based tool discovery keeps the agent's prompt small and constant as the tool collection grows, it allows agents to work with collections that are too large for the provider to accept at all, and in our end-to-end runs it did so without losing tool-selection accuracy. Four of the measurable targets were met: the token reduction (98.4% against a target of 80%), the stable retrieval context (+1.0% against ±20%), the search latency without reranking, and the reranking latency on GPU."));
B.push(P("Several targets were not met, and these point to the next steps. The main results table does not reach Recall@5 of 0.85 at 500 tools; the best configuration reaches 0.770, and only the reranking-depth sweep comes close at 0.841. Plain RRF fusion (0.669) was slightly worse than dense retrieval alone (0.688), so fusion only pays off together with expansion and reranking. Query decomposition reduced multi-tool full coverage at five results from 0.476 to 0.143 in the full pipeline, because splitting a request produced sub-queries that were too short to retrieve well. Reranking on CPU exceeds the 500 ms budget. The end-to-end agent evaluation is small, with four queries per setting, and the hosted model's malformed tool calls show that the extra steps of the retrieval agent also add more chances for model errors."));
B.push(P("These observations suggest clear improvements: adopting the dev-tuned reranking depth of 10 as the default, training or fine-tuning the reranker on tool-description data, weighting the retrievers in fusion instead of treating them equally, replacing heuristic decomposition with model-guided planning, and running a larger end-to-end evaluation with more queries and models. The prefetch mode, in which the top tools for the raw request are loaded before the first model call, can also remove one model call per request."));

// Chapter 5
B.push(...chapter(5, "CONCLUSION AND FUTURE SCOPE"));
B.push(H2("5.1 Summary of Findings"));
B.push(P("This project presented a retrieval layer that lets an LLM agent use a collection of 500 MCP tools while only ever seeing the handful it needs. The agent starts with two meta-tools, searches a Registry MCP server with a plain-language description of what it needs, loads the best match and calls it through the same protocol. A hybrid pipeline of BM25, dense embeddings, Reciprocal Rank Fusion, cross-encoder reranking and synthetic query expansion performs the search, and an evaluation harness measures accuracy, tokens and latency over nested tool sets from 10 to 500 tools."));
B.push(P("The main findings are that the retrieval agent's prompt stays at roughly the same size regardless of how many tools exist, using 98.4% fewer tool tokens than the baseline at 500 tools; that it keeps working where the all-tools approach is rejected by the provider; that the hybrid pipeline with expansion clearly outperforms single retrievers at scale, with synthetic query expansion as the most valuable component; and that search latency fits interactive use, with reranking on a GPU. The remaining gap to the 0.85 Recall@5 target at 500 tools shows that retrieval quality at the largest scale is the main area for further work."));
B.push(H2("5.2 Real-World Applicability"));
B.push(P("The approach applies wherever an assistant must reach many services. Enterprise assistants that connect to dozens of internal systems, such as ticketing, HR, finance and document stores, can expose hundreds of tools without paying for them in every prompt. MCP gateways and tool marketplaces can use the registry as a single entry point that routes requests to the right server. A student assistant like the one modelled in our corpus, covering timetables, notes, tasks, e-mail and files, can grow new capabilities simply by indexing new tools."));
B.push(P("Because the prompt size no longer depends on the number of tools, the approach is especially useful for cost-sensitive deployments and for smaller or locally hosted models with limited context windows. Because the registry is a standard MCP server, it can be adopted without modifying existing MCP clients."));
B.push(H2("5.3 Future Enhancements and Innovations"));
B.push(P("Several directions would strengthen the system further:", { after: 120 }));
B.push(...bullets([
  "**Better retrieval at scale**: train the reranker on tool descriptions and real user requests, learn fusion weights, and use the dev-tuned reranking depth by default to close the gap to the 0.85 Recall@5 target",
  "**Learning from usage**: record which retrieved tools were loaded and called successfully and use this feedback to improve ranking over time",
  "**Planning for multi-step tasks**: replace heuristic decomposition with model-guided planning that retrieves tools for each planned step",
  "**Conversation-level memory**: keep frequently used tools loaded across turns and unload unused ones, balancing context size against repeated searches",
  "**Larger end-to-end evaluation**: more queries, more tool-calling models and multi-turn tasks, including task-success checks against the sandbox state",
  "**Robustness to model errors**: extend structured-output handling so that malformed tool calls are corrected at the source for every provider",
  "**Deployment**: package the registry as a drop-in MCP server for desktop assistants and IDEs, with an index that updates automatically when servers are added",
]));
B.push(P("These enhancements would move the system from a research prototype towards a practical tool-discovery service for agents that need access to large and growing tool ecosystems.", { before: 120 }));

// References
B.push(new Paragraph({ pageBreakBefore: true, alignment: AlignmentType.CENTER, spacing: { before: 240, after: 300 }, children: [new TextRun({ text: "REFERENCES", font: FONT, size: 24, bold: true })] }));
const refs = [
  "T. Schick et al., “Toolformer: Language Models Can Teach Themselves to Use Tools,” in Proc. NeurIPS, 2023.",
  "Y. Qin et al., “ToolLLM: Facilitating Large Language Models to Master 16000+ Real-world APIs,” in Proc. ICLR, 2024.",
  "S. G. Patil, T. Zhang, X. Wang, and J. E. Gonzalez, “Gorilla: Large Language Model Connected with Massive APIs,” arXiv:2305.15334, 2023.",
  "S. Yao et al., “ReAct: Synergizing Reasoning and Acting in Language Models,” in Proc. ICLR, 2023.",
  "Anthropic, “Model Context Protocol Specification,” 2024. [Online]. Available: https://modelcontextprotocol.io",
  "S. Robertson and H. Zaragoza, “The Probabilistic Relevance Framework: BM25 and Beyond,” Foundations and Trends in Information Retrieval, vol. 3, no. 4, pp. 333–389, 2009.",
  "V. Karpukhin et al., “Dense Passage Retrieval for Open-Domain Question Answering,” in Proc. EMNLP, 2020.",
  "S. Xiao, Z. Liu, P. Zhang, and N. Muennighoff, “C-Pack: Packaged Resources To Advance General Chinese Embedding,” arXiv:2309.07597, 2023.",
  "L. Wang et al., “Text Embeddings by Weakly-Supervised Contrastive Pre-training,” arXiv:2212.03533, 2022.",
  "G. V. Cormack, C. L. A. Clarke, and S. Büttcher, “Reciprocal Rank Fusion Outperforms Condorcet and Individual Rank Learning Methods,” in Proc. ACM SIGIR, 2009.",
  "R. Nogueira and K. Cho, “Passage Re-ranking with BERT,” arXiv:1901.04085, 2019.",
  "R. Nogueira, W. Yang, J. Lin, and K. Cho, “Document Expansion by Query Prediction,” arXiv:1904.08375, 2019.",
  "J. Johnson, M. Douze, and H. Jégou, “Billion-scale Similarity Search with GPUs,” IEEE Transactions on Big Data, vol. 7, no. 3, pp. 535–547, 2021.",
  "N. Reimers and I. Gurevych, “Sentence-BERT: Sentence Embeddings using Siamese BERT-Networks,” in Proc. EMNLP-IJCNLP, 2019.",
];
refs.forEach((r, i) => B.push(new Paragraph({ alignment: AlignmentType.LEFT, spacing: { after: 240, line: 264 }, indent: { left: 0 }, children: runs(`[${i + 1}] ${r}`) })));

// Appendix
B.push(new Paragraph({ pageBreakBefore: true, alignment: AlignmentType.CENTER, spacing: { before: 240, after: 300 }, children: [new TextRun({ text: "APPENDIX", font: FONT, size: 24, bold: true })] }));
B.push(H2("A. Draft Research Paper"));
B.push(P("^^[Attach the draft research paper here.]^^", { after: 300 }));
B.push(H2("B. Plagiarism Report"));
B.push(P("^^[Attach the plagiarism report here.]^^"));

// ------------------------------------------------------------------ document
const page = { size: { width: 12240, height: 15840 }, margin: { top: 1440, right: 1440, bottom: 1440, left: 1440, header: 500, footer: 600 } };
const doc = new Document({
  creator: "Aditya Sridhar, Akshay Avinash",
  title: TITLE,
  styles: { default: { document: { run: { font: FONT, size: 24 } } } },
  numbering: { config: [{ reference: "bul", levels: [{ level: 0, format: LevelFormat.BULLET, text: "•", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 720, hanging: 360 } } } }] }] },
  sections: [
    { properties: { page }, headers: { default: frontHeader }, footers: { default: frontFooter }, children: front },
    { properties: { page: { ...page, pageNumbers: { start: 1 } } }, headers: { default: bodyHeader }, footers: { default: bodyFooter }, children: B },
  ],
});
Packer.toBuffer(doc).then((buf) => { fs.writeFileSync(OUT, buf); console.log("wrote", OUT, buf.length); });
