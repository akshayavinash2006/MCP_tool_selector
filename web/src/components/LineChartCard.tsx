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
  border: '3px solid #000',
  borderRadius: 0,
  boxShadow: '4px 4px 0 0 #000',
  fontSize: 12,
  fontFamily: 'var(--font-mono)',
  fontWeight: 600,
}

export default function LineChartCard({ title, caption, data, x, xLabel, series, format, domain, target, height = 260, accent = 'yellow' }: {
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
    <Card title={title} accent={accent}>
      {caption && <p className="mb-3 text-xs font-medium">{caption}</p>}
      <div style={{ height }}>
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={data} margin={{ top: 8, right: 16, bottom: 18, left: 4 }}>
            <CartesianGrid stroke="var(--chart-grid)" strokeDasharray="2 4" vertical={false} />
            <XAxis dataKey={x} stroke="var(--chart-axis)" strokeWidth={2} tick={{ fontSize: 12, fill: 'var(--chart-axis)', fontWeight: 700 }} tickLine={false}
              label={{ value: xLabel.toUpperCase(), position: 'insideBottom', offset: -10, fontSize: 11, fontWeight: 700, fill: 'var(--chart-axis)' }} />
            <YAxis stroke="var(--chart-axis)" tick={{ fontSize: 12, fill: 'var(--chart-axis)', fontWeight: 700 }} tickLine={false} axisLine={false}
              tickFormatter={format} domain={domain ?? ['auto', 'auto']} width={56} />
            <Tooltip contentStyle={tooltipStyle} labelFormatter={(l) => `${xLabel}: ${l}`}
              formatter={(v) => (typeof v === 'number' ? format(v) : String(v))} />
            {series.length > 1 && <Legend iconType="plainline" wrapperStyle={{ fontSize: 12, fontWeight: 700, paddingTop: 8 }} verticalAlign="top" height={28} />}
            {target && <ReferenceLine y={target.y} stroke="#000" strokeWidth={2} strokeDasharray="6 4"
              label={{ value: target.label, position: 'insideTopRight', fontSize: 11, fontWeight: 700, fill: '#000' }} />}
            {series.map((s) => (
              <Line key={s.key} dataKey={s.key} name={s.label} stroke={`var(--series-${s.slot})`} strokeWidth={3}
                dot={{ r: 5, strokeWidth: 2, stroke: '#000', fill: `var(--series-${s.slot})` }}
                activeDot={{ r: 7, strokeWidth: 2, stroke: '#000' }} connectNulls isAnimationActive={false} />
            ))}
          </LineChart>
        </ResponsiveContainer>
      </div>
    </Card>
  )
}
