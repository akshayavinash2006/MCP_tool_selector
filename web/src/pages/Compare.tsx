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

const field = 'w-full rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-900'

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
    return error ? <ErrorBox>{error}</ErrorBox> : <div className="flex items-center gap-2 text-sm text-slate-500"><Spinner /> Loading…</div>
  }

  return (
    <div className="grid grid-cols-[minmax(0,1fr)] gap-6 lg:grid-cols-[280px_minmax(0,1fr)]">
      <aside className="space-y-4">
        <Card title="Settings">
          <div className="space-y-3 text-sm">
            <label className="block">
              <span className="mb-1 block text-slate-500">Retrieval config</span>
              <select className={field} value={form.retrieval_config} onChange={(e) => set('retrieval_config', e.target.value)}>
                {opts.retrieval_configs.map((c) => <option key={c}>{c}</option>)}
              </select>
            </label>
            <label className="block">
              <span className="mb-1 block text-slate-500">LLM</span>
              <select className={field} value={form.llm_config} onChange={(e) => set('llm_config', e.target.value)}>
                {opts.llm_configs.map((c) => <option key={c.name} value={c.name}>{c.label}</option>)}
              </select>
            </label>
            <div>
              <span className="mb-1 block text-slate-500">Tools available (N)</span>
              <div className="flex flex-wrap gap-1">
                {opts.tool_counts.map((n) => (
                  <button key={n} onClick={() => set('tool_count', n)}
                    className={`rounded-md border px-2.5 py-1 tabular-nums ${form.tool_count === n ? 'border-slate-900 bg-slate-900 text-white dark:border-white dark:bg-white dark:text-slate-900' : 'border-slate-300 dark:border-slate-700'}`}>
                    {n}
                  </button>
                ))}
              </div>
            </div>
            <label className="block">
              <span className="mb-1 flex justify-between text-slate-500">k (tools per search) <span className="tabular-nums text-slate-900 dark:text-slate-100">{form.k}</span></span>
              <input type="range" min={opts.k_range[0]} max={opts.k_range[1]} value={form.k} onChange={(e) => set('k', Number(e.target.value))} className="w-full" />
            </label>
            <label className="flex items-center gap-2">
              <input type="checkbox" checked={form.run_baseline} onChange={(e) => set('run_baseline', e.target.checked)} />
              Run baseline too
            </label>
          </div>
        </Card>
        <Card title="Preset queries">
          <div className="space-y-1">
            {opts.presets.map((p) => (
              <button key={p.label} onClick={() => setQuery(p.query)}
                className={`block w-full rounded-md px-2 py-1.5 text-left text-sm hover:bg-slate-100 dark:hover:bg-slate-800 ${query === p.query ? 'bg-slate-100 dark:bg-slate-800' : ''}`}>
                <div className="font-medium">{p.label}</div>
                <div className="truncate text-xs text-slate-500">{p.query}</div>
              </button>
            ))}
          </div>
        </Card>
      </aside>

      <div className="min-w-0 space-y-4">
        <Card>
          <form className="flex flex-col gap-2 sm:flex-row" onSubmit={(e) => { e.preventDefault(); start() }}>
            <input className={`${field} flex-1 py-2`} value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Ask the agent something…" />
            <button type="submit" disabled={busy || !query.trim()}
              className="rounded-md bg-slate-900 px-5 py-2 text-sm font-medium text-white disabled:opacity-50 dark:bg-white dark:text-slate-900">
              {busy ? 'Running…' : 'Run'}
            </button>
          </form>
          {run && (
            <div className="mt-3 flex flex-wrap items-center gap-2 text-sm">
              {busy && <><Spinner /><span className="text-slate-500">{STATUS_TEXT[run.status]}</span></>}
              {run.status === 'done' && <span className="text-slate-500">Finished in {run.elapsed_s} s.</span>}
              {gt && <><span className="text-slate-500">Ground truth:</span>{gt.map((g) => <Badge key={g} tone="blue">{g}</Badge>)}</>}
            </div>
          )}
        </Card>

        {error && <ErrorBox>{error}</ErrorBox>}
        {run?.error && <ErrorBox>{run.error}</ErrorBox>}

        {run && (
          <>
            <div className="grid grid-cols-[minmax(0,1fr)] gap-4 xl:grid-cols-2">
              <TracePanel title="Baseline" subtitle={`all ${run.request.tool_count} tools in the prompt`} trace={run.baseline} gt={gt}
                pending={run.status === 'baseline' || run.status === 'loading'} skipped={!run.request.run_baseline} />
              <TracePanel title="Retrieval agent" subtitle="search_tools + load_tool" trace={run.dynamic} gt={gt}
                pending={busy && run.status !== 'error'} />
            </div>
            {run.search && <SearchPanel search={run.search} gt={gt} />}
          </>
        )}
      </div>
    </div>
  )
}
