import type { ReactNode } from 'react'
import { CartesianGrid, Legend, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { Card } from './ui'

export interface Series {
  key: string
  label: string
  slot: 1 | 2 | 3 | 4 // fixed categorical slot: color follows the entity
}

const tooltipStyle = {
  background: 'var(--chart-surface)',
  border: '1px solid var(--chart-grid)',
  borderRadius: 8,
  fontSize: 12,
}

export default function LineChartCard({ title, caption, data, x, xLabel, series, format, domain, target, height = 260 }: {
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
}) {
  return (
    <Card title={title}>
      {caption && <p className="-mt-2 mb-3 text-xs text-slate-500 dark:text-slate-400">{caption}</p>}
      <div style={{ height }}>
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={data} margin={{ top: 8, right: 16, bottom: 18, left: 4 }}>
            <CartesianGrid stroke="var(--chart-grid)" vertical={false} />
            <XAxis dataKey={x} stroke="var(--chart-axis)" tick={{ fontSize: 12, fill: 'var(--chart-axis)' }} tickLine={false}
              label={{ value: xLabel, position: 'insideBottom', offset: -10, fontSize: 12, fill: 'var(--chart-axis)' }} />
            <YAxis stroke="var(--chart-axis)" tick={{ fontSize: 12, fill: 'var(--chart-axis)' }} tickLine={false} axisLine={false}
              tickFormatter={format} domain={domain ?? ['auto', 'auto']} width={56} />
            <Tooltip contentStyle={tooltipStyle} labelFormatter={(l) => `${xLabel}: ${l}`}
              formatter={(v) => (typeof v === 'number' ? format(v) : String(v))} />
            {series.length > 1 && <Legend iconType="plainline" wrapperStyle={{ fontSize: 12, paddingTop: 8 }} verticalAlign="top" height={28} />}
            {target && <ReferenceLine y={target.y} stroke="var(--chart-axis)" strokeDasharray="4 4"
              label={{ value: target.label, position: 'insideTopRight', fontSize: 11, fill: 'var(--chart-axis)' }} />}
            {series.map((s) => (
              <Line key={s.key} dataKey={s.key} name={s.label} stroke={`var(--series-${s.slot})`} strokeWidth={2}
                dot={{ r: 4, strokeWidth: 2, stroke: 'var(--chart-surface)', fill: `var(--series-${s.slot})` }}
                activeDot={{ r: 6 }} connectNulls isAnimationActive={false} />
            ))}
          </LineChart>
        </ResponsiveContainer>
      </div>
    </Card>
  )
}
