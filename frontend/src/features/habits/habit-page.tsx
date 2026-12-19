import { cn } from 'cn'
import { ArrowLeft } from 'lucide-react'
import { useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router'
import { useHabitAnalytics, useHabits, useHistory } from '@/api/queries'
import type { Habit, HabitAnalytics } from '@/api/types'
import { ChartCard } from '@/components/charts/chart-card'
import { ColumnChart } from '@/components/charts/charts'
import { Delta, EmptyState, HabitIcon, Panel, QueryView } from '@/components/common'
import { Cell, ComparisonNote } from '@/features/analytics/overview-sections'
import { initialRange, RangePicker, toDates } from '@/features/analytics/range-picker'
import { HabitHistory } from '@/features/tracking/history-list'
import { useToday } from '@/hooks/use-user'
import { formatFull, formatLong, formatRange, formatShort } from '@/lib/date'
import { describeSchedule, formatPercent, formatStreak, formatValue, pluralise } from '@/lib/format'
import { colorVar } from '@/lib/habit'
import { HabitActions } from './habit-actions'

export default function HabitPage() {
  const id = Number(useParams().habitId)
  const query = useHabits()
  return (
    <QueryView query={query}>
      {(habits) => {
        const habit = habits.find((candidate) => candidate.id === id)
        return habit ? (
          <HabitDetails habit={habit} />
        ) : (
          <EmptyState icon={ArrowLeft} title="This habit does not exist">
            It may have been deleted.{' '}
            <Link to="/habits" className="underline">
              See all habits
            </Link>
          </EmptyState>
        )
      }}
    </QueryView>
  )
}

function HabitDetails({ habit }: { habit: Habit }) {
  const today = useToday()
  const navigate = useNavigate()
  const [range, setRange] = useState(() => initialRange(today, '30'))
  const { start, end } = toDates(range, today)
  const query = useHabitAnalytics(habit.id, start, end)
  const history = useHistory(10, habit.id)
  return (
    <>
      <Link
        to="/habits"
        className="mb-4 inline-flex items-center gap-1.5 text-sm text-muted-foreground hover:text-foreground"
      >
        <ArrowLeft className="size-4" aria-hidden /> Habits
      </Link>
      <header className="mb-6 flex items-start gap-4">
        <HabitIcon icon={habit.icon} color={habit.color} />
        <div className="min-w-0 flex-1">
          <h1 className="text-2xl font-semibold tracking-tight">{habit.name}</h1>
          <p className="mt-0.5 text-sm text-muted-foreground">
            {describeSchedule(habit)}. Started {formatFull(habit.start_date)}
            {habit.is_active ? '.' : ', archived.'}
          </p>
          {habit.description && (
            <p className="mt-2 max-w-prose text-sm text-pretty break-words">{habit.description}</p>
          )}
        </div>
        <HabitActions habit={habit} onDeleted={() => void navigate('/habits')} />
      </header>

      <div className="mb-5">
        <RangePicker
          value={range}
          today={today}
          presets={['7', '30', '90', 'custom']}
          onChange={setRange}
        />
      </div>
      <div className={cn('space-y-5 transition-opacity', query.isPlaceholderData && 'opacity-50')}>
        <QueryView query={query}>{(data) => <Analytics data={data} />}</QueryView>
        <Panel title="Latest entries">
          <QueryView query={history} blocks={1}>
            {(entries) =>
              entries.length ? (
                <HabitHistory entries={entries} today={today} />
              ) : (
                <p className="text-sm text-muted-foreground">Nothing recorded yet.</p>
              )
            }
          </QueryView>
        </Panel>
      </div>
    </>
  )
}

function Analytics({ data }: { data: HabitAnalytics }) {
  const { score, comparison, streak } = data
  const measured = data.habit_type !== 'boolean'
  const format = (value: number) => formatValue(value, data.habit_type, data.unit)
  return (
    <>
      <div className="overflow-hidden rounded-xl border bg-card">
        <dl className="grid grid-cols-2 lg:grid-cols-4 [&>*]:-mr-px [&>*]:-mb-px [&>*]:border-r [&>*]:border-b">
          <Cell label="Completion" value={formatPercent(score.completion_rate)}>
            {comparison.completion_delta != null && <Delta value={comparison.completion_delta} />}
          </Cell>
          <Cell label="Targets reached" value={String(Math.round(score.successes))}>
            of {Math.round(score.expected)} planned
          </Cell>
          <Cell label="Current streak" value={formatStreak(streak)}>
            Longest: {streak.longest}
          </Cell>
          <Cell label="All time" value={pluralise(streak.successful_days, 'day')}>
            {pluralise(streak.missed, `missed ${data.cadence}`)}
          </Cell>
          {measured && (
            <>
              <Cell label="Average" value={data.average == null ? '–' : format(data.average)}>
                per logged day
              </Cell>
              <Cell label="Maximum" value={data.maximum == null ? '–' : format(data.maximum)} />
              {data.habit_type !== 'rating' && <Cell label="Total" value={format(data.total)} />}
              <Cell label="Days logged" value={String(data.logged_days)}>
                of {data.days.length}
              </Cell>
            </>
          )}
        </dl>
        <ComparisonNote comparison={comparison} />
      </div>

      {measured && (
        <ChartCard
          title="Target and actual"
          description={
            data.days.some((day) => day.target != null)
              ? 'Per day. The dashed line is the daily target.'
              : 'Per day. The target applies to the whole week.'
          }
          table={{
            columns: ['Day', 'Actual', 'Target'],
            rows: data.days.map((day) => [
              formatLong(day.day),
              day.value == null ? '–' : format(day.value),
              day.target == null ? '–' : format(day.target),
            ]),
          }}
        >
          <ColumnChart
            ariaLabel={`${data.name}: recorded value and target for each day`}
            color={colorVar(data.color)}
            max={data.habit_type === 'rating' ? 10 : undefined}
            timeUnit={
              data.habit_type !== 'duration'
                ? undefined
                : data.unit === 'hours'
                  ? 'hours'
                  : 'minutes'
            }
            format={format}
            points={data.days.map((day) => ({
              label: formatShort(day.day),
              name: formatLong(day.day),
              value: day.value ?? 0,
              target: day.target,
            }))}
          />
        </ChartCard>
      )}
      <ChartCard
        title="Completion per week"
        description="Weeks run from Monday to Sunday. Those at the edges may be partial."
        table={{
          columns: ['Week', 'Completion', 'Targets'],
          rows: data.weeks.map((week) => [
            formatRange(week.period.start, week.period.end),
            formatPercent(week.score.completion_rate),
            `${Math.round(week.score.successes)} of ${Math.round(week.score.expected)}`,
          ]),
        }}
      >
        <ColumnChart
          ariaLabel={`${data.name}: completion rate per week`}
          color={colorVar(data.color)}
          max={100}
          format={formatPercent}
          points={data.weeks.map((week) => ({
            label: formatShort(week.period.start),
            name: formatRange(week.period.start, week.period.end),
            value: week.score.completion_rate,
          }))}
        />
      </ChartCard>
    </>
  )
}
