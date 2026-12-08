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
    <li className="border-2 border-ink bg-white">
      <button onClick={() => setOpen(!open)} className="flex w-full items-center gap-2 px-3 py-2 text-left text-sm hover:bg-pop-yellow/40">
        <span aria-hidden className={`border-2 border-ink px-1 font-mono text-[10px] font-bold uppercase ${call.meta ? 'bg-pop-blue' : 'bg-pop-orange'}`}>{call.meta ? 'meta' : 'tool'}</span>
        <span className="min-w-0 flex-1 truncate font-mono font-semibold">{call.name}</span>
        {!call.meta && call.args_valid === false && <Badge tone="amber">invalid args</Badge>}
        <Badge tone={call.ok ? 'green' : 'red'}>{call.ok ? 'ok' : 'failed'}</Badge>
        <span className="font-bold">{open ? '▾' : '▸'}</span>
      </button>
      {open && (
        <div className="space-y-2 border-t-2 border-ink px-3 py-3">
          <div className="text-xs font-bold tracking-wider uppercase">Arguments</div>
          <pre className="overflow-x-auto border-2 border-ink bg-ink p-2 font-mono text-xs text-pop-green">{JSON.stringify(call.arguments, null, 2)}</pre>
          <div className="text-xs font-bold tracking-wider uppercase">Result</div>
          <pre className="max-h-64 overflow-auto whitespace-pre-wrap break-words border-2 border-ink bg-ink p-2 font-mono text-xs text-pop-green">{call.result.slice(0, 1500)}</pre>
        </div>
      )}
    </li>
  )
}

export default function TracePanel({ title, subtitle, trace, gt, pending, skipped, accent = 'yellow' }: {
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
          {title} {subtitle && <span className="font-medium normal-case tracking-normal">· {subtitle}</span>}
        </span>
      }
      right={pending ? <Spinner /> : v === null ? null : <Badge tone={v ? 'green' : 'red'}>{v ? '✓ correct tool' : '✗ wrong tool'}</Badge>}
    >
      {skipped ? (
        <p className="text-sm font-medium">Skipped.</p>
      ) : !trace ? (
        <p className="text-sm font-medium">{pending ? 'Running…' : 'Waiting…'}</p>
      ) : (
        <div className="space-y-3">
          {trace.error && <ErrorBox>{trace.error}</ErrorBox>}
          <div className="flex flex-wrap items-center gap-1.5 text-sm">
            <span className="text-xs font-bold uppercase tracking-wider">Tools called:</span>
            {trace.chosen_tools.length ? (
              trace.chosen_tools.map((t) => (
                <Badge key={t} tone={gt ? (gt.includes(t) ? 'green' : 'red') : 'slate'}>
                  {t}
                </Badge>
              ))
            ) : (
              <span className="font-mono text-sm">none</span>
            )}
          </div>
          <div className="grid grid-cols-3 gap-3">
            <Stat label="Prompt tokens" value={fmt.int(trace.prompt_tokens)} hint="Summed over every LLM call in this run" />
            <Stat accent="pink" label="Tool-context tokens" value={fmt.int(trace.tool_context_tokens)} hint="Largest number of tokens spent on tool schemas in one prompt" />
            <Stat accent="blue" label="Latency" value={fmt.sec(trace.latency_ms_total)} hint={`LLM ${fmt.sec(trace.latency_ms_llm)} · retrieval ${fmt.sec(trace.latency_ms_retrieval)}`} />
          </div>
          {trace.calls.length > 0 && <ul className="space-y-1.5">{trace.calls.map((c, i) => <CallItem key={i} call={c} />)}</ul>}
          {trace.final_answer && (
            <div className="border-[3px] border-ink bg-pop-yellow p-3 text-sm whitespace-pre-wrap shadow-brut-sm">
              <span className="mr-1 bg-ink px-1.5 py-0.5 text-xs font-bold text-white uppercase">Answer</span>
              {trace.final_answer}
            </div>
          )}
        </div>
      )}
    </Card>
  )
}
