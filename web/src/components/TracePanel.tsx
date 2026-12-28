import { useState } from 'react'
import type { CallRecord, Trace } from '../api'
import { Badge, Card, ErrorBox, Spinner, Stat, fmt, type Accent } from './ui'

function verdict(chosen: string[], gt: string[] | null) {
  if (!gt) return null
  const hit = gt.some((g) => chosen.includes(g)) && (gt.length === 1 || gt.every((g) => chosen.includes(g)))
  return hit
}

function CallItem({ call }: { call: CallRecord }) {
  const [open, setOpen] = useState(false)
  return (
    <li className="overflow-hidden rounded-xl border border-edge bg-surface shadow-elev-1 transition-shadow duration-150 hover:shadow-elev-2">
      <button onClick={() => setOpen(!open)} className="flex w-full items-center gap-2 px-3 py-2 text-left text-sm hover:bg-canvas">
        <span aria-hidden className={`rounded px-1.5 py-0.5 font-mono text-[10px] font-semibold uppercase ${call.meta ? 'bg-indigo-50 text-indigo-700' : 'bg-orange-50 text-orange-700'}`}>{call.meta ? 'meta' : 'tool'}</span>
        <span className="min-w-0 flex-1 truncate font-mono font-semibold">{call.name}</span>
        {!call.meta && call.args_valid === false && <Badge tone="amber">invalid args</Badge>}
        <Badge tone={call.ok ? 'green' : 'red'}>{call.ok ? 'ok' : 'failed'}</Badge>
        <span className="text-muted">{open ? '▾' : '▸'}</span>
      </button>
      {open && (
        <div className="space-y-2 border-t border-edge bg-canvas/60 px-3 py-3">
          <div className="text-xs font-semibold text-muted">Arguments</div>
          <pre className="overflow-x-auto rounded-lg border border-gray-800 bg-gray-900 p-3 font-mono text-xs text-indigo-100 shadow-[inset_0_2px_4px_rgba(0,0,0,0.3)]">{JSON.stringify(call.arguments, null, 2)}</pre>
          <div className="text-xs font-semibold text-muted">Result</div>
          <pre className="max-h-64 whitespace-pre-wrap break-words overflow-auto rounded-lg border border-gray-800 bg-gray-900 p-3 font-mono text-xs text-indigo-100 shadow-[inset_0_2px_4px_rgba(0,0,0,0.3)]">{call.result.slice(0, 1500)}</pre>
        </div>
      )}
    </li>
  )
}

export default function TracePanel({ title, subtitle, trace, gt, pending, skipped, accent = 'violet' }: {
  title: string
  subtitle?: string
  trace: Trace | null
  gt: string[] | null
  pending: boolean
  skipped?: boolean
  accent?: Accent
}) {
  const v = trace ? verdict(trace.chosen_tools, gt) : null
  return (
    <Card
      accent={accent}
      title={
        <span>
          {title} {subtitle && <span className="font-normal text-muted">· {subtitle}</span>}
        </span>
      }
      right={pending ? <Spinner /> : v === null ? null : <Badge tone={v ? 'green' : 'red'}>{v ? '✓ correct tool' : '✗ wrong tool'}</Badge>}
    >
      {skipped ? (
        <p className="text-sm text-muted">Skipped.</p>
      ) : !trace ? (
        <p className="text-sm text-muted">{pending ? 'Running…' : 'Waiting…'}</p>
      ) : (
        <div className="space-y-4">
          {trace.error && <ErrorBox>{trace.error}</ErrorBox>}
          <div className="flex flex-wrap items-center gap-1.5 text-sm">
            <span className="text-xs font-semibold text-muted">Tools called:</span>
            {trace.chosen_tools.length ? (
              trace.chosen_tools.map((t) => (
                <Badge key={t} tone={gt ? (gt.includes(t) ? 'green' : 'red') : 'slate'}>
                  {t}
                </Badge>
              ))
            ) : (
              <span className="font-mono text-sm text-muted">none</span>
            )}
          </div>
          <div className="grid grid-cols-3 gap-3">
            <Stat label="Prompt tokens" value={fmt.int(trace.prompt_tokens)} hint="Summed over every LLM call in this run" />
            <Stat accent="pink" label="Tool-context tokens" value={fmt.int(trace.tool_context_tokens)} hint="Largest number of tokens spent on tool schemas in one prompt" />
            <Stat accent="blue" label="Latency" value={fmt.sec(trace.latency_ms_total)} hint={`LLM ${fmt.sec(trace.latency_ms_llm)} · retrieval ${fmt.sec(trace.latency_ms_retrieval)}`} />
          </div>
          {trace.calls.length > 0 && <ul className="space-y-2">{trace.calls.map((c, i) => <CallItem key={i} call={c} />)}</ul>}
          {trace.final_answer && (
            <div className="rounded-xl border border-indigo-100 bg-indigo-50/60 p-4 text-sm whitespace-pre-wrap shadow-[4px_4px_0_#e0e7ff,0_1px_2px_rgba(0,0,0,0.05)]">
              <span className="mr-1.5 rounded-md bg-indigo-deep px-1.5 py-0.5 text-xs font-semibold text-white">Answer</span>
              {trace.final_answer}
            </div>
          )}
        </div>
      )}
    </Card>
  )
}
