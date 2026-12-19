import { cn } from 'cn'
import {
  CalendarCheck,
  CalendarOff,
  ChevronLeft,
  ChevronRight,
  Flame,
  MessageSquareText,
} from 'lucide-react'
import { useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router'
import { useHabits, useHistory, useSaveEntry, useTrackingDay } from '@/api/queries'
import type { TrackingDay, TrackingItem } from '@/api/types'
import { EmptyState, HabitIcon, Meter, PageHeader, Panel, QueryView } from '@/components/common'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { Textarea } from '@/components/ui/textarea'
import { useToday } from '@/hooks/use-user'
import { addDays, formatLong, formatRelative, formatWeekday, isDay, weekdayOf } from '@/lib/date'
import { formatMinutes, formatNumber, formatPercent, formatValue, pluralise } from '@/lib/format'
import { colorVar } from '@/lib/habit'
import { EntryControl } from './entry-control'
import { HistoryList } from './history-list'

export default function TrackingPage() {
  const today = useToday()
  const params = useParams()
  const day = isDay(params.day) && params.day <= today ? params.day : today
  const query = useTrackingDay(day)

  return (
    <>
      <PageHeader title={formatRelative(day, today)} description={formatLong(day)} />
      <Tabs defaultValue="day">
        <TabsList className="mb-4">
          <TabsTrigger value="day">Day</TabsTrigger>
          <TabsTrigger value="history">History</TabsTrigger>
        </TabsList>
        <TabsContent value="day">
          <DayPicker day={day} today={today} />
          <div className={cn('mt-5 transition-opacity', query.isPlaceholderData && 'opacity-50')}>
            <QueryView query={query}>{(data) => <Day data={data} />}</QueryView>
          </div>
        </TabsContent>
        <TabsContent value="history">
          <History today={today} />
        </TabsContent>
      </Tabs>
    </>
  )
}

/** The selected day's week, with arrows to the neighbouring weeks. */
function DayPicker({ day, today }: { day: string; today: string }) {
  const navigate = useNavigate()
  const open = (next: string) => void navigate(next >= today ? '/track' : `/track/${next}`)
  const monday = addDays(day, -weekdayOf(day))
  return (
    <div className="flex flex-wrap items-center gap-2">
      <div className="flex min-w-0 basis-full items-center gap-1 rounded-xl border sm:flex-1 sm:basis-0 bg-card p-1.5">
        <Button
          variant="ghost"
          size="icon"
          aria-label="Previous week"
          onClick={() => open(addDays(day, -7))}
        >
          <ChevronLeft />
        </Button>
        <div className="grid flex-1 grid-cols-7 gap-1">
          {Array.from({ length: 7 }, (_, index) => addDays(monday, index)).map((date) => (
            <button
              key={date}
              type="button"
              disabled={date > today}
              aria-current={date === day ? 'date' : undefined}
              aria-label={formatLong(date)}
              onClick={() => open(date)}
              className={cn(
                'rounded-lg py-1.5 text-center text-xs text-muted-foreground transition-colors outline-none hover:bg-muted focus-visible:ring-[3px] focus-visible:ring-ring/50 disabled:pointer-events-none disabled:opacity-35',
                date === day && 'bg-primary text-primary-foreground hover:bg-primary',
              )}
            >
              {formatWeekday(date)}
              <span
                className={cn(
                  'block text-base font-semibold text-foreground',
                  date === day && 'text-primary-foreground',
                )}
              >
                {Number(date.slice(8))}
              </span>
            </button>
          ))}
        </div>
        <Button
          variant="ghost"
          size="icon"
          aria-label="Next week"
          disabled={addDays(monday, 7) > today}
          onClick={() => open(addDays(day, 7))}
        >
          <ChevronRight />
        </Button>
      </div>
      <Input
        type="date"
        aria-label="Go to a date"
        className="w-40 bg-card"
        value={day}
        max={today}
        onChange={(event) => isDay(event.target.value) && open(event.target.value)}
      />
      {day !== today && (
        <Button variant="outline" onClick={() => open(today)}>
          Today
        </Button>
      )}
    </div>
  )
}

function Day({ data }: { data: TrackingDay }) {
  const habits = useHabits()
  const { summary, items } = data
  if (!items.length) {
    const none = habits.data?.every((habit) => !habit.is_active)
    return (
      <EmptyState
        icon={none ? CalendarCheck : CalendarOff}
        title={none ? 'No active habits yet' : 'Nothing scheduled on this day'}
        action={
          <Button asChild variant={none ? 'default' : 'outline'}>
            <Link to="/habits">{none ? 'Create a habit' : 'See all habits'}</Link>
          </Button>
        }
      >
        {none
          ? 'Create one, and it will appear here on the days you planned.'
          : 'A day off does not affect any streak.'}
      </EmptyState>
    )
  }
  const due = items.filter((item) => item.is_due)
  const flexible = items.filter((item) => !item.is_due)
  return (
    <div className="grid items-start gap-5 lg:grid-cols-[1fr_260px]">
      <div className="space-y-6">
        {due.length > 0 && <ItemList title="Scheduled" items={due} day={data.day} />}
        {flexible.length > 0 && (
          <ItemList title="Any day this week" items={flexible} day={data.day} />
        )}
      </div>
      <Panel className="order-first lg:order-none">
        <p className="text-sm text-muted-foreground">Day completion</p>
        <p className="mt-1 text-4xl font-semibold tracking-tight">
          {formatPercent(summary.completion_rate)}
        </p>
        <Meter value={summary.completion_rate} label="Day completion" className="mt-3" />
        <dl className="mt-4 space-y-1.5 text-sm">
          <Row label="Targets reached" value={`${summary.completed} of ${summary.scheduled}`} />
          <Row label="Time" value={formatMinutes(summary.minutes)} />
        </dl>
        {data.categories.length > 1 && (
          <dl className="mt-4 space-y-1.5 border-t pt-4 text-sm">
            {data.categories.map((category) => (
              <Row
                key={category.name}
                label={category.name}
                swatch={colorVar(category.color)}
                value={formatPercent(category.completion_rate)}
              />
            ))}
          </dl>
        )}
      </Panel>
    </div>
  )
}

function Row({ label, value, swatch }: { label: string; value: string; swatch?: string }) {
  return (
    <div className="flex items-center justify-between gap-3">
      <dt className="flex min-w-0 items-center gap-2 text-muted-foreground">
        {swatch && (
          <span
            aria-hidden
            className="size-2.5 shrink-0 rounded-sm"
            style={{ background: swatch }}
          />
        )}
        <span className="truncate">{label}</span>
      </dt>
      <dd className="font-medium tabular-nums">{value}</dd>
    </div>
  )
}

function ItemList({ title, items, day }: { title: string; items: TrackingItem[]; day: string }) {
  return (
    <section>
      <h2 className="mb-2 text-sm font-medium text-muted-foreground">{title}</h2>
      <ul className="divide-y rounded-xl border bg-card">
        {items.map((item) => (
          // Keyed by day, so a half-typed value never follows to another date.
          <ItemRow key={`${item.habit_id}-${day}`} item={item} day={day} />
        ))}
      </ul>
    </section>
  )
}

function describeItem(item: TrackingItem): string {
  if (item.week) {
    const { done, target } = item.week
    return item.frequency === 'weekly_total'
      ? `${formatValue(done, item.habit_type, item.unit)} of ${formatValue(target, item.habit_type, item.unit)} this week`
      : `${formatNumber(done)} of ${pluralise(target, 'session')} this week`
  }
  if (item.habit_type === 'boolean') return item.category_name ?? 'Yes / no'
  const target = formatValue(item.target_value, item.habit_type, item.unit)
  if (item.habit_type === 'rating') return `Target ${target}`
  const value = item.entry?.value ?? 0
  return item.habit_type === 'duration'
    ? `${formatValue(value, 'duration', item.unit)} of ${target}`
    : `${formatNumber(value)} of ${target}`
}

function ItemRow({ item, day }: { item: TrackingItem; day: string }) {
  const [showNote, setShowNote] = useState(!!item.entry?.note)
  const save = useSaveEntry()
  const rate = item.week ? (100 * item.week.done) / item.week.target : item.completion_rate
  return (
    <li className="p-4">
      <div className="flex flex-wrap items-center gap-x-4 gap-y-3">
        <HabitIcon icon={item.icon} color={item.color} />
        <div className="min-w-40 flex-1">
          <div className="flex items-center gap-2">
            <Link to={`/habits/${item.habit_id}`} className="truncate font-medium hover:underline">
              {item.name}
            </Link>
            {item.streak.current > 1 && (
              <span className="inline-flex items-center gap-0.5 text-xs whitespace-nowrap text-muted-foreground">
                <Flame className="size-3.5" aria-hidden />
                {pluralise(item.streak.current, item.streak.cadence)}
              </span>
            )}
          </div>
          <p className="text-sm text-muted-foreground">{describeItem(item)}</p>
        </div>
        <EntryControl item={item} day={day} />
        <Button
          variant="ghost"
          size="icon"
          aria-expanded={showNote}
          aria-label={`Note for ${item.name}`}
          title="Note"
          className={cn('text-muted-foreground', item.entry?.note && 'text-primary')}
          onClick={() => setShowNote(!showNote)}
        >
          <MessageSquareText />
        </Button>
      </div>
      {(item.habit_type !== 'boolean' || item.week) && (
        <Meter
          value={rate}
          color={colorVar(item.color)}
          label={`${item.name}, progress`}
          className="mt-3 h-1.5"
        />
      )}
      {showNote && (
        <Textarea
          aria-label={`Note for ${item.name}`}
          placeholder="How did it go?"
          maxLength={1000}
          rows={2}
          defaultValue={item.entry?.note ?? ''}
          className="mt-3"
          onBlur={(event) => {
            const note = event.target.value.trim()
            if (note === (item.entry?.note ?? '')) return
            save.mutate({ habitId: item.habit_id, day, value: item.entry?.value ?? 0, note })
          }}
        />
      )}
    </li>
  )
}

const PAGE = 30

function History({ today }: { today: string }) {
  const [limit, setLimit] = useState(PAGE)
  const query = useHistory(limit)
  return (
    <QueryView query={query}>
      {(entries) =>
        entries.length ? (
          <Panel>
            <HistoryList entries={entries} today={today} />
            {entries.length === limit && limit < 200 && (
              <Button
                variant="outline"
                className="mt-4"
                onClick={() => setLimit(Math.min(200, limit + PAGE))}
              >
                Show more
              </Button>
            )}
          </Panel>
        ) : (
          <EmptyState icon={CalendarCheck} title="No entries yet">
            Everything you record will be listed here, most recent first.
          </EmptyState>
        )
      }
    </QueryView>
  )
}
