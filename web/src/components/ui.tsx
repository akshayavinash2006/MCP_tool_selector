import type { ReactNode } from 'react'

export type Accent = 'yellow' | 'pink' | 'blue' | 'green' | 'red' | 'orange' | 'violet' | 'white'

export const accentBg: Record<Accent, string> = {
  yellow: 'bg-pop-yellow',
  pink: 'bg-pop-pink',
  blue: 'bg-pop-blue',
  green: 'bg-pop-green',
  red: 'bg-pop-red',
  orange: 'bg-pop-orange',
  violet: 'bg-pop-violet',
  white: 'bg-white',
}

export function Card({ title, right, children, className = '', accent = 'yellow' }: {
  title?: ReactNode
  right?: ReactNode
  children: ReactNode
  className?: string
  accent?: Accent
}) {
  return (
    <section className={`border-[3px] border-ink bg-white shadow-brut ${className}`}>
      {(title || right) && (
        <div className={`flex items-center justify-between gap-2 border-b-[3px] border-ink px-4 py-2 ${accentBg[accent]}`}>
          <h2 className="text-sm font-bold tracking-wider uppercase">{title}</h2>
          {right}
        </div>
      )}
      <div className="p-4">{children}</div>
    </section>
  )
}

export function Stat({ label, value, hint, accent = 'yellow' }: { label: string; value: ReactNode; hint?: string; accent?: Accent }) {
  return (
    <div className={`border-[3px] border-ink px-3 py-2 shadow-brut-sm ${accentBg[accent]}`} title={hint}>
      <div className="text-[11px] font-bold tracking-wider uppercase">{label}</div>
      <div className="font-mono text-xl font-bold tabular-nums">{value}</div>
    </div>
  )
}

export function Spinner() {
  return <span aria-label="loading" className="inline-block h-4 w-4 animate-spin border-[3px] border-ink bg-pop-pink" />
}

export function Badge({ tone = 'slate', children }: { tone?: 'slate' | 'green' | 'red' | 'amber' | 'blue'; children: ReactNode }) {
  const tones = {
    slate: 'bg-white',
    green: 'bg-pop-green',
    red: 'bg-pop-red',
    amber: 'bg-pop-orange',
    blue: 'bg-pop-blue',
  }
  return (
    <span className={`inline-flex items-center gap-1 border-2 border-ink px-2 py-0.5 font-mono text-xs font-bold shadow-brut-sm ${tones[tone]}`}>
      {children}
    </span>
  )
}

export function ErrorBox({ children }: { children: ReactNode }) {
  return (
    <div className="border-[3px] border-ink bg-pop-red px-4 py-3 text-sm font-bold break-words shadow-brut">
      <span className="mr-2 bg-ink px-1.5 py-0.5 text-xs text-white uppercase">Error</span>
      {children}
    </div>
  )
}

export const fmt = {
  int: (n: number | null | undefined) => (n == null ? '—' : Math.round(n).toLocaleString()),
  pct: (n: number | null | undefined) => (n == null ? '—' : `${(n * 100).toFixed(0)}%`),
  sec: (ms: number | null | undefined) => (ms == null ? '—' : `${(ms / 1000).toFixed(2)} s`),
  num: (n: number | null | undefined, d = 3) => (n == null ? '—' : n.toFixed(d)),
}
