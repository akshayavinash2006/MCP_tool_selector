import type { SearchInfo } from '../api'
import { Card, fmt } from './ui'

const isScoreCol = (c: string) => c.endsWith('_score') || c.endsWith('_rank') || c === 'merge_rrf'

export default function SearchPanel({ search, gt }: { search: SearchInfo; gt: string[] | null }) {
  if (!search.per_search.length) {
    return (
      <Card title="Retrieved top-k">
        <p className="text-sm text-slate-500">The agent made no searches.</p>
      </Card>
    )
  }
  return (
    <Card title="Retrieved top-k with per-ranker scores">
      <div className="space-y-5">
        {search.per_search.map((s, i) => {
          const cols = Array.from(new Set(s.results.flatMap((r) => Object.keys(r).filter(isScoreCol))))
          return (
            <div key={i}>
              <div className="mb-2 text-sm">
                <span className="text-slate-500">search {i + 1}: </span>
                <em>“{s.query}”</em>
                <span className="text-slate-500"> · confidence {fmt.num(s.confidence)}</span>
              </div>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs tabular-nums">
                  <thead className="text-slate-500">
                    <tr className="border-b border-slate-200 dark:border-slate-800">
                      {gt && <th className="py-1.5 pr-2">relevant</th>}
                      <th className="py-1.5 pr-2">#</th>
                      <th className="py-1.5 pr-2">tool_id</th>
                      <th className="py-1.5 pr-2">score</th>
                      {cols.map((c) => (
                        <th key={c} className="py-1.5 pr-2">{c}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {s.results.map((r, j) => {
                      const rel = gt?.includes(r.tool_id)
                      return (
                        <tr key={r.tool_id} className={`border-b border-slate-100 dark:border-slate-800/60 ${rel ? 'bg-emerald-50 dark:bg-emerald-950/30' : ''}`}>
                          {gt && <td className="py-1.5 pr-2 text-emerald-600">{rel ? '✓' : ''}</td>}
                          <td className="py-1.5 pr-2 text-slate-400">{j + 1}</td>
                          <td className="py-1.5 pr-2 font-mono">{r.tool_id}</td>
                          <td className="py-1.5 pr-2">{fmt.num(r.score)}</td>
                          {cols.map((c) => {
                            const v = r[c]
                            return <td key={c} className="py-1.5 pr-2">{typeof v === 'number' ? (c.endsWith('_rank') ? v : fmt.num(v)) : '—'}</td>
                          })}
                        </tr>
                      )
                    })}
                  </tbody>
                </table>
              </div>
            </div>
          )
        })}
        {search.reformulated.length > 0 && (
          <p className="text-sm"><span className="text-slate-500">Fallback reformulations: </span><code>{JSON.stringify(search.reformulated)}</code></p>
        )}
        {search.subqueries.length > 0 && (
          <p className="text-sm"><span className="text-slate-500">Decomposed into: </span><code>{JSON.stringify(search.subqueries)}</code></p>
        )}
      </div>
    </Card>
  )
}
