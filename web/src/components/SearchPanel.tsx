import type { SearchInfo } from '../api'
import { Card, fmt } from './ui'

const isScoreCol = (c: string) => c.endsWith('_score') || c.endsWith('_rank') || c === 'merge_rrf'

export default function SearchPanel({ search, gt }: { search: SearchInfo; gt: string[] | null }) {
  if (!search.per_search.length) {
    return (
      <Card title="Retrieved top-k" accent="green">
        <p className="text-sm font-medium">The agent made no searches.</p>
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
                <span className="font-bold">search {i + 1}: </span>
                <em className="font-semibold">“{s.query}”</em>
                <span className="font-bold"> · confidence {fmt.num(s.confidence)}</span>
              </div>
              <div className="overflow-x-auto border-[3px] border-ink">
                <table className="w-full text-left font-mono text-xs tabular-nums">
                  <thead className="bg-ink text-white">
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
                        <tr key={r.tool_id} className={`border-t-2 border-ink ${rel ? 'bg-pop-green' : 'bg-white'}`}>
                          {gt && <td className="px-2 py-1.5 font-bold">{rel ? '✓' : ''}</td>}
                          <td className="px-2 py-1.5">{j + 1}</td>
                          <td className="px-2 py-1.5 font-bold">{r.tool_id}</td>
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
          <p className="text-sm"><span className="font-bold">Fallback reformulations: </span><code className="border-2 border-ink bg-white px-1 font-mono">{JSON.stringify(search.reformulated)}</code></p>
        )}
        {search.subqueries.length > 0 && (
          <p className="text-sm"><span className="font-bold">Decomposed into: </span><code className="border-2 border-ink bg-white px-1 font-mono">{JSON.stringify(search.subqueries)}</code></p>
        )}
      </div>
    </Card>
  )
}
