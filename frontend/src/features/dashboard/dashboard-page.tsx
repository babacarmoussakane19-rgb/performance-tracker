import { ArrowRight, CalendarCheck, CircleCheck, Plus, Sprout } from 'lucide-react'
import type { ReactNode } from 'react'
import { Link } from 'react-router'
import { useDashboard, useTrackingDay } from '@/api/queries'
import type { Dashboard, HabitScore } from '@/api/types'
import { ChartCard } from '@/components/charts/chart-card'
import { ColumnChart, TrendChart } from '@/components/charts/charts'
import { Heatmap } from '@/components/charts/heatmap'
import {
  Delta,
  EmptyState,
  HabitIcon,
  Meter,
  PageHeader,
  Panel,
  QueryView,
} from '@/components/common'
import { Button } from '@/components/ui/button'
import { HabitFormDialog } from '@/features/habits/habit-form'
import { EntryControl } from '@/features/tracking/entry-control'
import { HistoryList } from '@/features/tracking/history-list'
import { useToday, useUser } from '@/hooks/use-user'
import { formatLong, formatShort, formatWeekday } from '@/lib/date'
import {
  describeStreak,
  formatMinutes,
  formatPercent,
  pluralise,
  rollingAverage,
} from '@/lib/format'
import { colorVar } from '@/lib/habit'
import { InsightList } from './insight-list'

export default function DashboardPage() {
  const user = useUser()
  const today = useToday()
  const query = useDashboard()
  return (
    <>
      <PageHeader title={`Hello, ${user.display_name}`} description={formatLong(today)}>
        <Button asChild>
          <Link to="/track">
            <CalendarCheck /> Track today
          </Link>
        </Button>
      </PageHeader>
      <QueryView query={query} blocks={4}>
        {(data) =>
          data.active_habits === 0 && data.total_entries === 0 ? (
            <EmptyState
              icon={Sprout}
              title="Start with one habit"
              action={
                <HabitFormDialog>
                  <Button>
                    <Plus /> Create a habit
                  </Button>
                </HabitFormDialog>
              }
            >
              Choose something you can measure, such as 20 minutes of reading. Your scores, streaks
              and charts are built from what you log.
            </EmptyState>
          ) : (
            <Content data={data} today={today} />
          )
        }
      </QueryView>
    </>
  )
}

function Content({ data, today }: { data: Dashboard; today: string }) {
  const { week, last_30_days: month, consistency } = data
  // Today is unfinished: including it would bend every curve downwards.
  const finished = month.days.filter((day) => day.day < today)
  return (
    <div className="space-y-5">
      <div className="grid gap-5 lg:grid-cols-[1.55fr_1fr]">
        <Panel>
          <div className="flex flex-wrap items-end justify-between gap-x-8 gap-y-2">
            <div>
              <h2 className="text-sm text-muted-foreground">Consistency, last 30 days</h2>
              <p className="mt-1 text-6xl font-semibold tracking-tighter">
                {formatPercent(consistency.consistency)}
              </p>
            </div>
            <p className="max-w-60 pb-1 text-sm text-pretty text-muted-foreground">
              {consistency.consistency == null
                ? 'Your score appears once a first day is complete.'
                : `${Math.round(consistency.successes)} of ${Math.round(consistency.expected)} planned targets fully reached.`}
            </p>
          </div>
          <div className="mt-6">
            <Heatmap days={data.heatmap} />
          </div>
        </Panel>
        <TodayPanel data={data} today={today} />
      </div>

      <dl className="grid grid-cols-2 overflow-hidden rounded-xl border bg-card sm:grid-cols-3 xl:grid-cols-6 [&>*]:-mr-px [&>*]:-mb-px [&>*]:border-r [&>*]:border-b">
        <Figure
          label="Weekly productivity"
          value={formatPercent(week.score.performance)}
          note={
            week.comparison.available && week.comparison.performance_delta != null ? (
              <span className="flex flex-wrap items-center gap-x-1">
                <Delta value={week.comparison.performance_delta} /> on last week
              </span>
            ) : (
              'No comparison yet'
            )
          }
        />
        <Figure
          label="Time this week"
          value={formatMinutes(week.minutes)}
          note="In duration habits"
        />
        <Figure
          label="Current streak"
          value={pluralise(data.activity_streak.current, 'day')}
          note="With a target reached"
        />
        <Figure
          label="Longest streak"
          value={pluralise(data.activity_streak.longest, 'day')}
          note="All time"
        />
        <Figure label="Active habits" value={String(data.active_habits)} note="Not archived" />
        <Figure
          label="Activities logged"
          value={data.total_entries.toLocaleString('en-GB')}
          note="All time"
        />
      </dl>

      <div className="grid gap-5 lg:grid-cols-2">
        <ChartCard
          title="This week"
          description="Completion per day, partial progress included"
          table={{
            columns: ['Day', 'Completion', 'Targets', 'Time'],
            rows: week.days.map((day) => [
              formatLong(day.day),
              formatPercent(day.completion_rate),
              `${day.completed} of ${day.scheduled}`,
              formatMinutes(day.minutes),
            ]),
          }}
        >
          <ColumnChart
            ariaLabel="Completion rate for each day of this week"
            max={100}
            format={formatPercent}
            points={week.days.map((day) => ({
              label: formatWeekday(day.day),
              name: formatLong(day.day),
              value: day.completion_rate,
              details: [`${day.completed} of ${day.scheduled} targets reached`],
            }))}
          />
        </ChartCard>
        <ChartCard
          title="Last 30 days"
          description="Completion, 7-day average of finished days"
          table={{
            columns: ['Day', 'Completion', '7-day average'],
            rows: finished.map((day, index) => [
              formatShort(day.day),
              formatPercent(day.completion_rate),
              formatPercent(rollingAverage(finished, index)),
            ]),
          }}
        >
          <TrendChart
            ariaLabel="Seven-day average completion over the last 30 days"
            max={100}
            format={formatPercent}
            points={finished.map((day, index) => ({
              label: formatShort(day.day),
              name: `7 days to ${formatShort(day.day)}`,
              value: rollingAverage(finished, index),
              details: [`That day: ${formatPercent(day.completion_rate)}`],
            }))}
          />
        </ChartCard>
      </div>

      <div className="grid items-start gap-5 lg:grid-cols-[1.55fr_1fr]">
        <div className="space-y-5">
          <Panel
            title="Habits"
            description="Performance over the last 30 days"
            action={
              <Button variant="ghost" size="sm" asChild>
                <Link to="/habits">
                  All habits <ArrowRight />
                </Link>
              </Button>
            }
          >
            {month.habits.length ? (
              <HabitOverview habits={month.habits} />
            ) : (
              <p className="text-sm text-muted-foreground">
                Habits appear here after their first scheduled day.
              </p>
            )}
          </Panel>
          <Panel title="Recent activity">
            {data.recent.length ? (
              <HistoryList entries={data.recent} today={today} />
            ) : (
              <p className="text-sm text-muted-foreground">Your latest entries will show here.</p>
            )}
          </Panel>
        </div>
        <Panel title="Insights">
          {data.insights.length ? (
            <InsightList insights={data.insights} />
          ) : (
            <p className="text-sm text-pretty text-muted-foreground">
              Patterns are pointed out after about two weeks of entries. Nothing stands out so far.
            </p>
          )}
        </Panel>
      </div>
    </div>
  )
}

function Figure({ label, value, note }: { label: string; value: string; note: ReactNode }) {
  return (
    <div className="p-4">
      <dt className="text-sm text-muted-foreground">{label}</dt>
      <dd className="mt-1 text-2xl font-semibold tracking-tight">{value}</dd>
      <dd className="mt-0.5 text-xs text-muted-foreground">{note}</dd>
    </div>
  )
}

/** What is left to do, recordable in place. */
function TodayPanel({ data, today }: { data: Dashboard; today: string }) {
  const tracking = useTrackingDay(today)
  const { today: summary } = data
  const open = tracking.data?.items.filter(
    (item) =>
      !item.is_successful && (item.is_due || (item.week && item.week.done < item.week.target)),
  )
  return (
    <Panel className="flex flex-col">
      <div className="flex items-baseline justify-between gap-3">
        <h2 className="font-semibold">Today</h2>
        <p className="text-sm text-muted-foreground">
          {summary.scheduled
            ? `${formatPercent(summary.completion_rate)}, ${summary.completed} of ${summary.scheduled} done`
            : 'Nothing scheduled'}
        </p>
      </div>
      <Meter value={summary.completion_rate} label="Today's completion" className="mt-3" />
      {open && open.length > 0 ? (
        <ul className="mt-2 divide-y">
          {open.slice(0, 4).map((item) => (
            <li key={item.habit_id} className="flex flex-wrap items-center gap-x-3 gap-y-2 py-3">
              <HabitIcon icon={item.icon} color={item.color} size="sm" />
              <span className="min-w-24 flex-1 text-sm font-medium">{item.name}</span>
              <EntryControl item={item} day={today} />
            </li>
          ))}
        </ul>
      ) : (
        open && (
          <p className="flex flex-1 items-center justify-center gap-2 py-8 text-sm text-muted-foreground">
            <CircleCheck className="size-5 text-good" aria-hidden />
            {summary.completed ? 'All done for today.' : 'Nothing left for today.'}
          </p>
        )
      )}
      {open && open.length > 4 && (
        <Button variant="ghost" size="sm" asChild className="mt-auto self-start">
          <Link to="/track">
            {open.length - 4} more <ArrowRight />
          </Link>
        </Button>
      )}
    </Panel>
  )
}

export function HabitOverview({ habits }: { habits: HabitScore[] }) {
  return (
    <ul className="space-y-1">
      {habits.map((habit) => (
        <li key={habit.habit_id}>
          <Link
            to={`/habits/${habit.habit_id}`}
            className="-mx-2 grid grid-cols-[auto_1fr_auto] items-center gap-x-3 rounded-lg px-2 py-2 outline-none hover:bg-muted focus-visible:ring-[3px] focus-visible:ring-ring/50"
          >
            <HabitIcon icon={habit.icon} color={habit.color} size="sm" />
            <span className="min-w-0">
              <span className="flex items-baseline justify-between gap-3 text-sm">
                <span className="truncate font-medium">{habit.name}</span>
                <span className="text-xs whitespace-nowrap text-muted-foreground">
                  {describeStreak(habit.streak)}
                </span>
              </span>
              <Meter
                value={habit.score.performance}
                color={colorVar(habit.color)}
                label={`${habit.name}, performance`}
                className="mt-1.5 h-1.5"
              />
            </span>
            <span className="w-11 text-right text-sm font-semibold tabular-nums">
              {formatPercent(habit.score.performance)}
            </span>
          </Link>
        </li>
      ))}
    </ul>
  )
}
