import { useEffect, useRef, useState } from 'react'
import { api, type Options, type Run, type RunRequest } from '../api'
import SearchPanel from '../components/SearchPanel'
import TracePanel from '../components/TracePanel'
import { Badge, Card, ErrorBox, Spinner } from '../components/ui'

const STATUS_TEXT: Record<string, string> = {
  queued: 'Queued (another run is in progress)…',
  loading: 'Loading retrieval models and LLM (first run of a config takes ~30 s)…',
  baseline: 'Running baseline agent…',
  dynamic: 'Running retrieval agent…',
}

const field = 'layer-field'

export default function Compare() {
  const [opts, setOpts] = useState<Options | null>(null)
  const [form, setForm] = useState<RunRequest | null>(null)
  const [query, setQuery] = useState('')
  const [run, setRun] = useState<Run | null>(null)
  const [error, setError] = useState<string | null>(null)
  const timer = useRef<number | undefined>(undefined)

  useEffect(() => {
    api.options().then((o) => {
      setOpts(o)
      setForm(o.defaults)
      setQuery(o.presets[0]?.query ?? '')
    }).catch((e) => setError(`Cannot reach the API (is "python -m api" running?) — ${e.message}`))
    return () => window.clearTimeout(timer.current)
  }, [])

  const poll = (id: string) => {
    api.getRun(id).then((r) => {
      setRun(r)
      if (r.status !== 'done' && r.status !== 'error') timer.current = window.setTimeout(() => poll(id), 1000)
    }).catch((e) => setError(e.message))
  }

  const start = async () => {
    if (!form || !query.trim()) return
    window.clearTimeout(timer.current)
    setError(null)
    try {
      const r = await api.startRun({ ...form, query })
      setRun(r)
      poll(r.id)
    } catch (e) {
      setError((e as Error).message)
    }
  }

  const busy = run !== null && run.status !== 'done' && run.status !== 'error'
  const set = <K extends keyof RunRequest>(k: K, v: RunRequest[K]) => setForm((f) => (f ? { ...f, [k]: v } : f))
  const gt = run?.ground_truth ?? null

  if (!opts || !form) {
    return error ? <ErrorBox>{error}</ErrorBox> : <div className="flex items-center gap-2 text-sm text-muted"><Spinner /> Loading…</div>
  }

  return (
    <div className="grid grid-cols-[minmax(0,1fr)] gap-8 lg:grid-cols-[280px_minmax(0,1fr)]">
      <aside className="space-y-6">
        <Card title="Settings" accent="blue">
          <div className="space-y-3 text-sm">
            <label className="block">
              <span className="layer-label">Retrieval config</span>
              <select className={field} value={form.retrieval_config} onChange={(e) => set('retrieval_config', e.target.value)}>
                {opts.retrieval_configs.map((c) => <option key={c}>{c}</option>)}
              </select>
            </label>
            <label className="block">
              <span className="layer-label">LLM</span>
              <select className={field} value={form.llm_config} onChange={(e) => set('llm_config', e.target.value)}>
                {opts.llm_configs.map((c) => <option key={c.name} value={c.name}>{c.label}</option>)}
              </select>
            </label>
            <div>
              <span className="layer-label">Tools available (N)</span>
              <div className="flex flex-wrap gap-2">
                {opts.tool_counts.map((n) => (
                  <button key={n} onClick={() => set('tool_count', n)}
                    data-active={form.tool_count === n} className="layer-chip font-mono tabular-nums">
                    {n}
                  </button>
                ))}
              </div>
            </div>
            <label className="block">
              <span className="layer-label flex items-center justify-between">k (tools per search) <span className="rounded-md bg-indigo-50 px-2 py-0.5 font-mono text-indigo-800 tabular-nums shadow-elev-1">{form.k}</span></span>
              <input type="range" min={opts.k_range[0]} max={opts.k_range[1]} value={form.k} onChange={(e) => set('k', Number(e.target.value))} className="w-full" />
            </label>
            <label className="flex items-center gap-2 font-medium">
              <input className="h-4 w-4" type="checkbox" checked={form.run_baseline} onChange={(e) => set('run_baseline', e.target.checked)} />
              Run baseline too
            </label>
          </div>
        </Card>
        <Card title="Preset queries" accent="pink">
          <div className="space-y-2">
            {opts.presets.map((p) => (
              <button key={p.label} onClick={() => setQuery(p.query)}
                className={`block w-full rounded-xl border px-3 py-2 text-left text-sm transition-[transform,box-shadow,border-color] duration-150 hover:-translate-y-0.5 hover:shadow-elev-3 ${query === p.query ? 'border-indigo bg-indigo-50 shadow-elev-2' : 'border-edge bg-surface shadow-elev-1'}`}>
                <div className="text-xs font-semibold text-ink">{p.label}</div>
                <div className="truncate text-xs text-muted">{p.query}</div>
              </button>
            ))}
          </div>
        </Card>
      </aside>

      <div className="min-w-0 space-y-6">
        <div className="ml-4 mt-4">
        <div className="layer-stack p-6">
          <div className="mb-3 text-xs font-semibold tracking-widest text-muted uppercase">Query</div>
          <form className="flex flex-col gap-3 sm:flex-row" onSubmit={(e) => { e.preventDefault(); start() }}>
            <input className={`${field} flex-1 py-3 text-base`} value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Ask the agent something…" />
            <button type="submit" disabled={busy || !query.trim()}
              className="layer-btn layer-btn-primary px-8 text-base">
              {busy ? 'Running…' : 'Run ▶'}
            </button>
          </form>
          {run && (
            <div className="mt-4 flex flex-wrap items-center gap-2 border-t border-edge pt-4 text-sm text-muted">
              {busy && <><Spinner /><span className="font-medium text-ink">{STATUS_TEXT[run.status]}</span></>}
              {run.status === 'done' && <span className="font-medium text-ink">Finished in {run.elapsed_s} s.</span>}
              {gt && <><span className="font-medium text-ink">Ground truth:</span>{gt.map((g) => <Badge key={g} tone="blue">{g}</Badge>)}</>}
            </div>
          )}
        </div>
        </div>

        {error && <ErrorBox>{error}</ErrorBox>}
        {run?.error && <ErrorBox>{run.error}</ErrorBox>}

        {run && (
          <>
            <div className="grid grid-cols-[minmax(0,1fr)] gap-6 xl:grid-cols-2">
              <TracePanel accent="orange" title="Baseline" subtitle={`all ${run.request.tool_count} tools in the prompt`} trace={run.baseline} gt={gt}
                pending={run.status === 'baseline' || run.status === 'loading'} skipped={!run.request.run_baseline} />
              <TracePanel accent="violet" title="Retrieval agent" subtitle="search_tools + load_tool" trace={run.dynamic} gt={gt}
                pending={busy && run.status !== 'error'} />
            </div>
            {run.search && <SearchPanel search={run.search} gt={gt} />}
          </>
        )}
      </div>
    </div>
  )
}
