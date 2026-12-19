import {
  Area,
  Bar,
  CartesianGrid,
  ComposedChart,
  Line,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { timeTicks } from '@/lib/format'

export interface Point {
  /** Axis label. */
  label: string
  /** Longer label, for the tooltip. */
  name: string
  value: number | null
  /** Extra lines for the tooltip. */
  details?: string[]
  target?: number | null
}

interface ChartProps {
  points: Point[]
  format: (value: number) => string
  /** Fixed upper bound, for percentages. */
  max?: number
  /** Set when values are durations, to get round ticks. */
  timeUnit?: 'minutes' | 'hours'
  height?: number
  ariaLabel: string
}

const axis = {
  stroke: 'var(--muted-foreground)',
  tick: { fill: 'var(--muted-foreground)', fontSize: 12 },
  tickLine: false,
  axisLine: false,
}

function ChartTooltip({
  active,
  payload,
  format,
}: {
  active?: boolean
  payload?: readonly { payload?: unknown }[]
  format: (value: number) => string
}) {
  const point = payload?.[0]?.payload as Point | undefined
  if (!active || !point) return null
  return (
    <div className="rounded-lg border bg-popover px-3 py-2 text-sm shadow-md">
      <p className="text-muted-foreground">{point.name}</p>
      <p className="font-semibold">
        {point.value == null ? 'Nothing scheduled' : format(point.value)}
      </p>
      {point.target != null && (
        <p className="text-muted-foreground">Target {format(point.target)}</p>
      )}
      {point.details?.map((line) => (
        <p key={line} className="text-muted-foreground">
          {line}
        </p>
      ))}
    </div>
  )
}

function Frame({
  points,
  format,
  max,
  timeUnit,
  height = 220,
  ariaLabel,
  children,
}: ChartProps & { children: React.ReactNode }) {
  const perHour = timeUnit === 'hours' ? 60 : 1
  const highest = Math.max(
    0,
    ...points.map((point) => Math.max(point.value ?? 0, point.target ?? 0)),
  )
  const ticks =
    max === 100
      ? [0, 25, 50, 75, 100]
      : timeUnit && timeTicks(highest * perHour).map((tick) => tick / perHour)
  return (
    <div role="img" aria-label={ariaLabel} style={{ height }}>
      <ResponsiveContainer width="100%" height="100%">
        <ComposedChart data={points} margin={{ top: 8, right: 4, bottom: 0, left: 0 }}>
          <CartesianGrid vertical={false} stroke="var(--grid)" />
          <XAxis
            dataKey="label"
            {...axis}
            minTickGap={points.length <= 7 ? 0 : 16}
            tickMargin={8}
          />
          <YAxis
            {...axis}
            width={52}
            domain={[0, max ?? ticks?.at(-1) ?? 'auto']}
            ticks={ticks}
            tickFormatter={format}
          />
          <Tooltip
            cursor={{ fill: 'var(--muted)', stroke: 'var(--border)' }}
            isAnimationActive={false}
            content={({ active, payload }) => (
              <ChartTooltip active={active} payload={payload} format={format} />
            )}
          />
          {children}
        </ComposedChart>
      </ResponsiveContainer>
    </div>
  )
}

export function ColumnChart({
  color = 'var(--series)',
  ...props
}: ChartProps & { color?: string }) {
  const hasTarget = props.points.some((point) => point.target != null)
  return (
    <Frame {...props}>
      <Bar
        dataKey="value"
        fill={color}
        maxBarSize={24}
        radius={[4, 4, 0, 0]}
        isAnimationActive={false}
      />
      {hasTarget && (
        // Stepped, because a habit's target may change within the range.
        <Line
          dataKey="target"
          type="stepAfter"
          stroke="var(--muted-foreground)"
          strokeWidth={1.5}
          strokeDasharray="6 4"
          dot={false}
          activeDot={false}
          connectNulls
          isAnimationActive={false}
        />
      )}
    </Frame>
  )
}

export function TrendChart({ color = 'var(--series)', ...props }: ChartProps & { color?: string }) {
  return (
    <Frame {...props}>
      <Area
        dataKey="value"
        type="linear"
        stroke={color}
        strokeWidth={2}
        strokeLinecap="round"
        strokeLinejoin="round"
        fill={color}
        fillOpacity={0.1}
        dot={false}
        activeDot={{ r: 5, stroke: 'var(--card)', strokeWidth: 2, fill: color }}
        connectNulls
        isAnimationActive={false}
      />
    </Frame>
  )
}
