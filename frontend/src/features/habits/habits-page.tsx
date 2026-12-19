import { ListChecks, Plus, Search } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router'
import { useHabits } from '@/api/queries'
import type { Habit } from '@/api/types'
import { EmptyState, HabitIcon, PageHeader, QueryView, Segmented } from '@/components/common'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { describeSchedule, describeStreak, formatPercent, formatStreak } from '@/lib/format'
import { HabitActions } from './habit-actions'
import { HabitFormDialog } from './habit-form'

export default function HabitsPage() {
  const query = useHabits()
  const [status, setStatus] = useState<'active' | 'archived'>('active')
  const [search, setSearch] = useState('')

  const newHabit = (
    <HabitFormDialog>
      <Button>
        <Plus /> New habit
      </Button>
    </HabitFormDialog>
  )

  return (
    <>
      <PageHeader title="Habits" description="What you track, how often, and towards which target.">
        {newHabit}
      </PageHeader>
      <QueryView query={query}>
        {(habits) => {
          if (!habits.length) {
            return (
              <EmptyState icon={ListChecks} title="No habits yet" action={newHabit}>
                A habit can be a simple yes or no, an amount, a duration, a count or a rating.
              </EmptyState>
            )
          }
          const term = search.trim().toLowerCase()
          const shown = habits.filter(
            (habit) =>
              habit.is_active === (status === 'active') &&
              (!term ||
                habit.name.toLowerCase().includes(term) ||
                habit.category?.name.toLowerCase().includes(term)),
          )
          return (
            <>
              <div className="mb-4 flex flex-wrap items-center gap-3">
                <Segmented
                  label="Status"
                  value={status}
                  onChange={setStatus}
                  options={[
                    { value: 'active', label: 'Active' },
                    { value: 'archived', label: 'Archived' },
                  ]}
                />
                <div className="relative min-w-48 flex-1 sm:max-w-xs">
                  <Search
                    aria-hidden
                    className="absolute top-2.5 left-3 size-4 text-muted-foreground"
                  />
                  <Input
                    type="search"
                    aria-label="Search habits"
                    placeholder="Name or category"
                    className="bg-card pl-9"
                    value={search}
                    onChange={(event) => setSearch(event.target.value)}
                  />
                </div>
              </div>
              {shown.length ? (
                <HabitList habits={shown} />
              ) : (
                <p className="rounded-xl border border-dashed bg-card py-12 text-center text-sm text-muted-foreground">
                  {term ? 'No habit matches this search.' : `No ${status} habits.`}
                </p>
              )}
            </>
          )
        }}
      </QueryView>
    </>
  )
}

function HabitList({ habits }: { habits: Habit[] }) {
  return (
    <ul className="divide-y rounded-xl border bg-card">
      {habits.map((habit) => (
        <li key={habit.id} className="flex items-center gap-4 p-4">
          <HabitIcon icon={habit.icon} color={habit.color} />
          <div className="min-w-0 flex-1">
            <Link to={`/habits/${habit.id}`} className="font-medium hover:underline">
              {habit.name}
            </Link>
            <p className="text-sm text-pretty text-muted-foreground">
              {describeSchedule(habit)}
              {habit.category && ` (${habit.category.name})`}
            </p>
            <p className="mt-1 text-sm text-muted-foreground sm:hidden">
              {formatPercent(habit.completion_rate)} completion,{' '}
              {describeStreak(habit.streak).toLowerCase()}
            </p>
          </div>
          <Stat label="Completion" value={formatPercent(habit.completion_rate)} />
          <Stat label="Streak" value={formatStreak(habit.streak)} />
          <Stat label="Best" value={String(habit.streak.longest)} />
          <HabitActions habit={habit} />
        </li>
      ))}
    </ul>
  )
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div className="hidden w-20 text-right sm:block">
      <p className="text-xs text-muted-foreground">{label}</p>
      <p className="font-semibold tabular-nums">{value}</p>
    </div>
  )
}
