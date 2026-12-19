import { cn } from 'cn'
import { ArrowDownRight, ArrowRight, ArrowUpRight } from 'lucide-react'
import type { ReactNode } from 'react'
import { Link } from 'react-router'
import type { Comparison, HabitScore, Overview } from '@/api/types'
import { ChartCard } from '@/components/charts/chart-card'
import { ColumnChart, type Point } from '@/components/charts/charts'
import { Delta, HabitIcon, Meter, Panel } from '@/components/common'
import { formatLong, formatRange, formatShort, formatWeekday } from '@/lib/date'
import { formatMinutes, formatPercent, formatStreak } from '@/lib/format'
import { colorVar } from '@/lib/habit'

// Past this length, daily columns become too thin to read: weeks take over.
const MAX_DAILY_COLUMNS = 31

const TRENDS = {
  improving: { label: 'Improving', icon: ArrowUpRight },
  declining: { label: 'Declining', icon: ArrowDownRight },
  stable: { label: 'Stable', icon: ArrowRight },
}

export function ScoreStrip({ overview }: { overview: Overview }) {
  const { score, comparison, trend } = overview
  const Trend = trend ? TRENDS[trend] : null
  // A trend compares two halves of at least a week each.
  const showTrend = overview.days.length >= 14
  return (
    <div className="overflow-hidden rounded-xl border bg-card">
      <dl
        className={cn(
          'grid grid-cols-2 [&>*]:-mr-px [&>*]:-mb-px [&>*]:border-r [&>*]:border-b',
          showTrend ? 'lg:grid-cols-5' : 'lg:grid-cols-4',
        )}
      >
        <Cell label="Performance" value={formatPercent(score.performance)} large={showTrend}>
          {comparison.performance_delta != null && <Delta value={comparison.performance_delta} />}
        </Cell>
        <Cell label="Completion" value={formatPercent(score.completion_rate)}>
          {comparison.completion_delta != null && <Delta value={comparison.completion_delta} />}
        </Cell>
        <Cell label="Consistency" value={formatPercent(score.consistency)}>
          {Math.round(score.successes)} of {Math.round(score.expected)} targets
        </Cell>
        <Cell label="Time invested" value={formatMinutes(overview.minutes)}>
          {comparison.minutes_delta != null && (
            <>
              {comparison.minutes_delta < 0 ? '−' : '+'}
              {formatMinutes(Math.abs(comparison.minutes_delta))}
            </>
          )}
        </Cell>
        {showTrend && (
          <Cell
            label="Trend"
            value={
              Trend ? (
                <span className="inline-flex items-center gap-1.5">
                  <Trend.icon className="size-5" aria-hidden /> {Trend.label}
                </span>
              ) : (
                '–'
              )
            }
          >
            {Trend ? 'Second half against first' : 'Needs 14 rated days'}
          </Cell>
        )}
      </dl>
      <ComparisonNote comparison={comparison} />
    </div>
  )
}

export function ComparisonNote({ comparison }: { comparison: Comparison }) {
  return (
    <p className="border-t px-4 py-2.5 text-sm text-muted-foreground">
      {comparison.available && comparison.previous
        ? `Changes are measured against ${formatRange(comparison.previous.start, comparison.previous.end)}.`
        : comparison.reason}
    </p>
  )
}

export function Cell({
  label,
  value,
  large,
  children,
}: {
  label: string
  value: ReactNode
  large?: boolean
  children?: ReactNode
}) {
  return (
    <div className={large ? 'col-span-2 p-4 lg:col-span-1' : 'p-4'}>
      <dt className="text-sm text-muted-foreground">{label}</dt>
      <dd className="mt-1 text-2xl font-semibold tracking-tight">{value}</dd>
      <dd className="mt-0.5 min-h-5 text-sm text-muted-foreground">{children}</dd>
    </div>
  )
}

interface Bucket {
  label: string
  name: string
  rate: number | null
  minutes: number
}

function toBuckets(overview: Overview): Bucket[] {
  if (overview.days.length <= MAX_DAILY_COLUMNS) {
    return overview.days.map((day) => ({
      label: overview.days.length <= 7 ? formatWeekday(day.day) : formatShort(day.day),
      name: formatLong(day.day),
      rate: day.completion_rate,
      minutes: day.minutes,
    }))
  }
  return overview.weeks.map(({ period, score, minutes }) => ({
    label: formatShort(period.start),
    name: formatRange(period.start, period.end),
    rate: score.completion_rate,
    minutes,
  }))
}

export function EvolutionCharts({ overview }: { overview: Overview }) {
  const buckets = toBuckets(overview)
  const by = overview.days.length <= MAX_DAILY_COLUMNS ? 'day' : 'week'
  const points = (key: 'rate' | 'minutes'): Point[] =>
    buckets.map((bucket) => ({ label: bucket.label, name: bucket.name, value: bucket[key] }))
  const hasTime = overview.minutes > 0
  return (
    <div className={hasTime ? 'grid gap-5 lg:grid-cols-2' : ''}>
      <ChartCard
        title={`Completion per ${by}`}
        description="Partial progress included"
        table={{
          columns: [by === 'day' ? 'Day' : 'Week', 'Completion'],
          rows: buckets.map((bucket) => [bucket.name, formatPercent(bucket.rate)]),
        }}
      >
        <ColumnChart
          ariaLabel={`Completion rate per ${by}`}
          max={100}
          format={formatPercent}
          points={points('rate')}
        />
      </ChartCard>
      {hasTime && (
        <ChartCard
          title={`Time per ${by}`}
          description="From habits measured in minutes or hours"
          table={{
            columns: [by === 'day' ? 'Day' : 'Week', 'Time'],
            rows: buckets.map((bucket) => [bucket.name, formatMinutes(bucket.minutes)]),
          }}
        >
          <ColumnChart
            ariaLabel={`Time invested per ${by}`}
            timeUnit="minutes"
            format={formatMinutes}
            points={points('minutes')}
          />
        </ChartCard>
      )}
    </div>
  )
}

export function CategoryPanel({ overview }: { overview: Overview }) {
  return (
    <Panel title="By category" description="Completion, with the time invested">
      <ul className="space-y-4">
        {overview.categories.map((category) => (
          <li key={category.name} className="text-sm">
            <div className="flex items-baseline justify-between gap-3">
              <span className="truncate font-medium">{category.name}</span>
              <span className="whitespace-nowrap text-muted-foreground">
                {category.minutes > 0 && `${formatMinutes(category.minutes)}, `}
                <span className="font-semibold text-foreground tabular-nums">
                  {formatPercent(category.score.completion_rate)}
                </span>
              </span>
            </div>
            <Meter
              value={category.score.completion_rate}
              color={colorVar(category.color)}
              label={`${category.name}, completion`}
              className="mt-1.5"
            />
          </li>
        ))}
      </ul>
    </Panel>
  )
}

export function HabitRanking({ habits }: { habits: HabitScore[] }) {
  return (
    <div className="-mx-5 overflow-x-auto px-5">
      <table className="w-full min-w-[34rem] text-sm">
        <thead className="text-left text-muted-foreground">
          <tr className="border-b [&>th]:pb-2 [&>th]:font-medium [&>th:not(:first-child)]:pl-4 [&>th:not(:first-child)]:text-right">
            <th>Habit</th>
            <th>Performance</th>
            <th>Completion</th>
            <th>Targets</th>
            <th>Streak</th>
          </tr>
        </thead>
        <tbody className="tabular-nums">
          {habits.map((habit) => (
            <tr
              key={habit.habit_id}
              className="border-b last:border-0 [&>td]:py-2.5 [&>td:not(:first-child)]:pl-4 [&>td:not(:first-child)]:text-right"
            >
              <td>
                <Link
                  to={`/habits/${habit.habit_id}`}
                  className="flex items-center gap-2.5 font-medium hover:underline"
                >
                  <HabitIcon icon={habit.icon} color={habit.color} size="sm" />
                  {habit.name}
                </Link>
              </td>
              <td className="font-semibold">{formatPercent(habit.score.performance)}</td>
              <td>{formatPercent(habit.score.completion_rate)}</td>
              <td>
                {Math.round(habit.score.successes)} of {Math.round(habit.score.expected)}
              </td>
              <td>{formatStreak(habit.streak)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
