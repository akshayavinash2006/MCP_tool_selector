import type { ReactNode } from 'react'

export type Accent = 'yellow' | 'pink' | 'blue' | 'green' | 'red' | 'orange' | 'violet' | 'white'

// accent = a small colour marker on the card's title, not a full fill
export const accentDot: Record<Accent, string> = {
  yellow: 'bg-amber-400',
  pink: 'bg-pink-400',
  blue: 'bg-sky-500',
  green: 'bg-emerald-500',
  red: 'bg-rose-500',
  orange: 'bg-orange-400',
  violet: 'bg-indigo',
  white: 'bg-gray-300',
}

const accentTint: Record<Accent, string> = {
  yellow: 'bg-amber-50',
  pink: 'bg-pink-50',
  blue: 'bg-sky-50',
  green: 'bg-emerald-50',
  red: 'bg-rose-50',
  orange: 'bg-orange-50',
  violet: 'bg-indigo-50',
  white: 'bg-gray-50',
}

export function Card({ title, right, children, className = '', accent = 'violet', lift = false }: {
  title?: ReactNode
  right?: ReactNode
  children: ReactNode
  className?: string
  accent?: Accent
  lift?: boolean
}) {
  return (
    <section className={`layer-card ${lift ? 'layer-card-lift' : ''} ${className}`}>
      {(title || right) && (
        <div className="flex items-center justify-between gap-2 border-b border-edge px-5 py-3">
          <h2 className="flex min-w-0 items-center gap-2.5 text-sm font-semibold text-ink">
            <span aria-hidden className={`h-2.5 w-2.5 shrink-0 rounded-full ${accentDot[accent]} shadow-[0_0_0_3px_#fff,0_0_0_4px_#e0e0e0]`} />
            <span className="min-w-0">{title}</span>
          </h2>
          {right}
        </div>
      )}
      <div className="p-5">{children}</div>
    </section>
  )
}

export function Stat({ label, value, hint, accent = 'violet' }: { label: string; value: ReactNode; hint?: string; accent?: Accent }) {
  return (
    <div className={`rounded-xl border border-edge px-3 py-2.5 shadow-elev-2 ${accentTint[accent]}`} title={hint}>
      <div className="flex items-center gap-1.5 text-[11px] font-medium text-muted">
        <span aria-hidden className={`h-1.5 w-1.5 rounded-full ${accentDot[accent]}`} />
        {label}
      </div>
      <div className="mt-0.5 font-mono text-xl font-semibold tabular-nums text-ink">{value}</div>
    </div>
  )
}

export function Spinner() {
  return <span role="status" aria-label="loading" className="inline-block h-4 w-4 animate-spin rounded-full border-2 border-sheet-2 border-t-indigo-deep" />
}

export function Badge({ tone = 'slate', children }: { tone?: 'slate' | 'green' | 'red' | 'amber' | 'blue'; children: ReactNode }) {
  const tones = {
    slate: 'border-edge bg-surface text-ink',
    green: 'border-emerald-200 bg-emerald-50 text-emerald-800',
    red: 'border-rose-200 bg-rose-50 text-rose-800',
    amber: 'border-amber-200 bg-amber-50 text-amber-800',
    blue: 'border-indigo-200 bg-indigo-50 text-indigo-800',
  }
  return (
    <span className={`inline-flex items-center gap-1 rounded-md border px-2 py-0.5 font-mono text-xs font-medium shadow-elev-1 ${tones[tone]}`}>
      {children}
    </span>
  )
}

export function ErrorBox({ children }: { children: ReactNode }) {
  return (
    <div role="alert" className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm break-words text-rose-900 shadow-[4px_4px_0_#fecdd3,0_1px_2px_rgba(0,0,0,0.05)]">
      <span className="mr-2 rounded-md bg-rose-600 px-1.5 py-0.5 text-xs font-semibold text-white">Error</span>
      {children}
    </div>
  )
}

export function SectionTitle({ children }: { children: ReactNode }) {
  return (
    <h2 className="flex items-center gap-3 text-xs font-semibold tracking-widest text-muted uppercase">
      {children}
      <span aria-hidden className="h-px flex-1 bg-edge" />
    </h2>
  )
}

export const fmt = {
  int: (n: number | null | undefined) => (n == null ? '—' : Math.round(n).toLocaleString()),
  pct: (n: number | null | undefined) => (n == null ? '—' : `${(n * 100).toFixed(0)}%`),
  sec: (ms: number | null | undefined) => (ms == null ? '—' : `${(ms / 1000).toFixed(2)} s`),
  num: (n: number | null | undefined, d = 3) => (n == null ? '—' : n.toFixed(d)),
}
