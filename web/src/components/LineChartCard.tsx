import type { ReactNode } from 'react'
import { CartesianGrid, Legend, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { Card, type Accent } from './ui'

export interface Series {
  key: string
  label: string
  slot: 1 | 2 | 3 | 4 // fixed categorical slot: color follows the entity
}

const tooltipStyle = {
  background: 'var(--chart-surface)',
  border: '1px solid #e0e0e0',
  borderRadius: 12,
  boxShadow: '0 10px 15px -3px rgba(0,0,0,0.1), 0 4px 6px -4px rgba(0,0,0,0.1)',
  fontSize: 12,
  fontFamily: 'var(--font-mono)',
}

export default function LineChartCard({ title, caption, data, x, xLabel, series, format, domain, target, height = 260, accent = 'violet' }: {
  title: ReactNode
  caption?: ReactNode
  data: Record<string, number | null>[]
  x: string
  xLabel: string
  series: Series[]
  format: (v: number) => string
  domain?: [number, number]
  target?: { y: number; label: string }
  height?: number
  accent?: Accent
}) {
  return (
    <Card title={title} accent={accent} lift>
      {caption && <p className="mb-3 text-xs text-muted">{caption}</p>}
      <div style={{ height }}>
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={data} margin={{ top: 8, right: 16, bottom: 18, left: 4 }}>
            <CartesianGrid stroke="var(--chart-grid)" strokeDasharray="2 4" vertical={false} />
            <XAxis dataKey={x} stroke="var(--chart-grid)" tick={{ fontSize: 12, fill: 'var(--chart-axis)' }} tickLine={false}
              label={{ value: xLabel, position: 'insideBottom', offset: -10, fontSize: 11, fontWeight: 500, fill: 'var(--chart-axis)' }} />
            <YAxis stroke="var(--chart-axis)" tick={{ fontSize: 12, fill: 'var(--chart-axis)' }} tickLine={false} axisLine={false}
              tickFormatter={format} domain={domain ?? ['auto', 'auto']} width={56} />
            <Tooltip contentStyle={tooltipStyle} labelFormatter={(l) => `${xLabel}: ${l}`}
              formatter={(v) => (typeof v === 'number' ? format(v) : String(v))} />
            {series.length > 1 && <Legend iconType="plainline" wrapperStyle={{ fontSize: 12, fontWeight: 500, paddingTop: 8 }} verticalAlign="top" height={28} />}
            {target && <ReferenceLine y={target.y} stroke="#6366f1" strokeWidth={1.5} strokeDasharray="6 4"
              label={{ value: target.label, position: 'insideTopRight', fontSize: 11, fontWeight: 600, fill: '#4f46e5' }} />}
            {series.map((s) => (
              <Line key={s.key} dataKey={s.key} name={s.label} stroke={`var(--series-${s.slot})`} strokeWidth={2.5}
                dot={{ r: 4, strokeWidth: 2, stroke: '#fff', fill: `var(--series-${s.slot})` }}
                activeDot={{ r: 6, strokeWidth: 3, stroke: '#fff' }} connectNulls isAnimationActive={false} />
            ))}
          </LineChart>
        </ResponsiveContainer>
      </div>
    </Card>
  )
}
