import { useEffect, useMemo, useState } from 'react'
import Markdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { api, type AgentResult, type Results, type Row } from '../api'
import LineChartCard, { type Series } from '../components/LineChartCard'
import { Badge, Card, ErrorBox, Spinner, fmt } from '../components/ui'

// A small fixed set keeps lines distinguishable; the full numbers are in the table below.
const RECALL_SERIES: Series[] = [
  { key: 'bm25', label: 'BM25', slot: 1 },
  { key: 'dense_bge', label: 'Dense (bge)', slot: 2 },
  { key: 'hybrid_rrf', label: 'Hybrid RRF', slot: 3 },
  { key: 'hybrid_rerank_expansion', label: 'Hybrid + rerank + expansion', slot: 4 },
]
const TOOL_COUNTS = ['10', '50', '100', '200', '500']

function DataTable({ rows, digits = 3 }: { rows: Row[]; digits?: number }) {
  if (!rows.length) return <p className="text-sm text-slate-500">No data yet.</p>
  const cols = Object.keys(rows[0])
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-left text-xs tabular-nums">
        <thead className="text-slate-500">
          <tr className="border-b border-slate-200 dark:border-slate-800">{cols.map((c) => <th key={c} className="py-1.5 pr-3 font-medium">{c}</th>)}</tr>
        </thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i} className="border-b border-slate-100 dark:border-slate-800/60">
              {cols.map((c) => {
                const v = r[c]
                return <td key={c} className="py-1.5 pr-3">{typeof v === 'number' ? (Number.isInteger(v) ? v : v.toFixed(digits)) : String(v)}</td>
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function agentSeries(agent: AgentResult[], metric: 'tool_accuracy' | 'prompt_tokens') {
  const baseline = agent.find((a) => a.mode === 'baseline')
  const dynamic = agent.find((a) => a.mode !== 'baseline')
  const ns = Array.from(new Set(agent.flatMap((a) => a.points.map((p) => p.tool_count)))).sort((a, b) => a - b)
  return ns.map((n) => {
    const b = baseline?.points.find((p) => p.tool_count === n)
    const d = dynamic?.points.find((p) => p.tool_count === n)
    const bVal = b ? b[metric] : null
    return { tool_count: n, baseline: bVal, dynamic: d ? d[metric] : null }
  })
}

export default function ResultsPage() {
  const [data, setData] = useState<Results | null>(null)
  const [error, setError] = useState<string | null>(null)
  useEffect(() => {
    api.results().then(setData).catch((e) => setError(e.message))
  }, [])

  const recall = useMemo(() => {
    const rows = data?.tables.recall5_by_tool_count ?? []
    return TOOL_COUNTS.map((n) => {
      const point: Record<string, number | null> = { tool_count: Number(n) }
      for (const s of RECALL_SERIES) {
        const row = rows.find((r) => r.config_name === s.key)
        point[s.key] = row && typeof row[n] === 'number' ? (row[n] as number) : null
      }
      return point
    })
  }, [data])

  if (error) return <ErrorBox>Cannot load results — {error}</ErrorBox>
  if (!data) return <div className="flex items-center gap-2 text-sm text-slate-500"><Spinner /> Loading…</div>

  const t = data.tables
  const tokens = (t.tokens ?? []).map((r) => ({ tool_count: r.tool_count as number, baseline: r.baseline_prompt_tokens as number, retrieval: r.retrieval_prompt_tokens as number }))
  const rerank = (t.rerank_tradeoff ?? []).map((r) => ({ top_n: r.top_n as number, recall: r.recall_at_5 as number }))
  const agentAcc = agentSeries(data.agent, 'tool_accuracy')
  const agentTok = agentSeries(data.agent, 'prompt_tokens')
  const agentSeriesDef: Series[] = [{ key: 'baseline', label: 'Baseline (all tools)', slot: 2 }, { key: 'dynamic', label: 'Retrieval agent', slot: 1 }]

  return (
    <div className="space-y-6">
      {(t.targets ?? []).length > 0 && (
        <Card title="Targets">
          <ul className="space-y-2 text-sm">
            {t.targets.map((r, i) => (
              <li key={i} className="flex flex-wrap items-center gap-2">
                <Badge tone={r.met === 'yes' || r.met === true ? 'green' : 'red'}>{r.met === 'yes' || r.met === true ? '✓ met' : '✗ not met'}</Badge>
                <span>{String(r.target)}</span>
                <span className="text-slate-500">— {String(r.value)}</span>
              </li>
            ))}
          </ul>
        </Card>
      )}

      <section className="space-y-3">
        <h2 className="text-base font-semibold">End-to-end agent</h2>
        {data.agent.length === 0 ? (
          <Card><p className="text-sm text-slate-500">No agent runs yet. Run <code>python -m scripts.run_eval --suite agent --llm-config llm_groq</code>.</p></Card>
        ) : (
          <>
            <div className="flex flex-wrap gap-2 text-xs text-slate-500">
              {data.agent.map((a) => (
                <span key={a.run_id}><Badge>{a.config_name}</Badge> {a.model ?? ''} · {a.points.reduce((s, p) => s + p.n, 0)} queries · {a.run_id}</span>
              ))}
            </div>
            <div className="grid grid-cols-[minmax(0,1fr)] gap-4 lg:grid-cols-2">
              <LineChartCard title="Tool-selection accuracy" caption="Share of queries where the agent called the ground-truth tool(s). Baseline errors at N > 128 are provider tool-count limits."
                data={agentAcc} x="tool_count" xLabel="tools available (N)" series={agentSeriesDef} format={fmt.pct} domain={[0, 1]} />
              <LineChartCard title="Prompt tokens per query" caption="Summed over every LLM call in the episode. Averaged over queries where the LLM ran; a missing point means every request was rejected (prompt or tool list too large)."
                data={agentTok} x="tool_count" xLabel="tools available (N)" series={agentSeriesDef} format={(v) => fmt.int(v)} />
            </div>
          </>
        )}
      </section>

      <section className="space-y-3">
        <h2 className="text-base font-semibold">Retrieval</h2>
        <div className="grid grid-cols-[minmax(0,1fr)] gap-4 lg:grid-cols-2">
          <LineChartCard title="Recall@5 vs tool count" caption="Test split. Dashed line: the 0.85 target at 500 tools."
            data={recall} x="tool_count" xLabel="tools in corpus (N)" series={RECALL_SERIES} format={(v) => v.toFixed(2)} domain={[0, 1]} target={{ y: 0.85, label: 'target 0.85' }} />
          <LineChartCard title="Tool-context prompt size" caption="Tokens in the prompt for tool schemas: all N in the prompt vs. retrieved top-k."
            data={tokens} x="tool_count" xLabel="tools available (N)" series={[{ key: 'baseline', label: 'All tools in prompt', slot: 2 }, { key: 'retrieval', label: 'Retrieval (top-k)', slot: 1 }]} format={(v) => fmt.int(v)} />
          <LineChartCard title="Reranker depth vs Recall@5" caption="Cross-encoder reranks the top-n fused candidates (0 = no rerank). Latency per depth is in the table below."
            data={rerank} x="top_n" xLabel="rerank top-n" series={[{ key: 'recall', label: 'Recall@5', slot: 1 }]} format={(v) => v.toFixed(3)} />
          <Card title="Latency budget"><DataTable rows={t.latency_nfr ?? []} digits={1} /></Card>
        </div>
      </section>

      <section className="space-y-3">
        <h2 className="text-base font-semibold">Tables</h2>
        <Card title="Recall@5 by tool count (all configs)"><DataTable rows={t.recall5_by_tool_count ?? []} /></Card>
        <Card title="Ablation"><DataTable rows={t.ablation ?? []} /></Card>
        <Card title="Rerank tradeoff"><DataTable rows={t.rerank_tradeoff ?? []} /></Card>
        <Card title="Expansion effect by query type"><DataTable rows={t.expansion_effect ?? []} /></Card>
      </section>

      {data.report_md && (
        <Card title="Full report (results/REPORT.md)">
          <article className="prose-sm max-w-none space-y-3 text-sm [&_h1]:text-xl [&_h1]:font-semibold [&_h2]:mt-6 [&_h2]:text-lg [&_h2]:font-semibold [&_h3]:font-semibold [&_table]:w-full [&_table]:text-xs [&_td]:border-b [&_td]:border-slate-100 [&_td]:py-1 [&_td]:pr-3 [&_th]:pr-3 [&_th]:text-left [&_code]:rounded [&_code]:bg-slate-100 [&_code]:px-1 dark:[&_code]:bg-slate-800 dark:[&_td]:border-slate-800 [&_ul]:list-disc [&_ul]:pl-5 [&_img]:max-w-full overflow-x-auto">
            <Markdown remarkPlugins={[remarkGfm]} urlTransform={(u) => u.replace(/^(\.\/)?figures\//, '/figures/')}>{data.report_md}</Markdown>
          </article>
        </Card>
      )}
    </div>
  )
}
