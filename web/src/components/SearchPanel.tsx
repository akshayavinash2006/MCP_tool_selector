import type { SearchInfo } from '../api'
import { Card, fmt } from './ui'

const isScoreCol = (c: string) => c.endsWith('_score') || c.endsWith('_rank') || c === 'merge_rrf'

export default function SearchPanel({ search, gt }: { search: SearchInfo; gt: string[] | null }) {
  if (!search.per_search.length) {
    return (
      <Card title="Retrieved top-k" accent="green">
        <p className="text-sm text-muted">The agent made no searches.</p>
      </Card>
    )
  }
  return (
    <Card title="Retrieved top-k with per-ranker scores" accent="green">
      <div className="space-y-5">
        {search.per_search.map((s, i) => {
          const cols = Array.from(new Set(s.results.flatMap((r) => Object.keys(r).filter(isScoreCol))))
          return (
            <div key={i}>
              <div className="mb-2 text-sm">
                <span className="font-semibold">search {i + 1}: </span>
                <em className="text-ink">“{s.query}”</em>
                <span className="text-muted"> · confidence {fmt.num(s.confidence)}</span>
              </div>
              <div className="overflow-x-auto rounded-xl border border-edge shadow-elev-1">
                <table className="w-full text-left font-mono text-xs tabular-nums">
                  <thead className="bg-canvas text-muted">
                    <tr>
                      {gt && <th className="px-2 py-1.5">relevant</th>}
                      <th className="px-2 py-1.5">#</th>
                      <th className="px-2 py-1.5">tool_id</th>
                      <th className="px-2 py-1.5">score</th>
                      {cols.map((c) => (
                        <th key={c} className="px-2 py-1.5">{c}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {s.results.map((r, j) => {
                      const rel = gt?.includes(r.tool_id)
                      return (
                        <tr key={r.tool_id} className={`border-t border-edge ${rel ? 'bg-emerald-50' : 'bg-surface'}`}>
                          {gt && <td className="px-2 py-1.5 font-semibold text-emerald-700">{rel ? '✓' : ''}</td>}
                          <td className="px-2 py-1.5">{j + 1}</td>
                          <td className="px-2 py-1.5 font-semibold">{r.tool_id}</td>
                          <td className="px-2 py-1.5">{fmt.num(r.score)}</td>
                          {cols.map((c) => {
                            const v = r[c]
                            return <td key={c} className="px-2 py-1.5">{typeof v === 'number' ? (c.endsWith('_rank') ? v : fmt.num(v)) : '—'}</td>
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
          <p className="text-sm"><span className="font-semibold">Fallback reformulations: </span><code className="layer-code">{JSON.stringify(search.reformulated)}</code></p>
        )}
        {search.subqueries.length > 0 && (
          <p className="text-sm"><span className="font-semibold">Decomposed into: </span><code className="layer-code">{JSON.stringify(search.subqueries)}</code></p>
        )}
      </div>
    </Card>
  )
}
