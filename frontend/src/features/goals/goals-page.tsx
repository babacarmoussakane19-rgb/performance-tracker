import { Flag, Pencil, Plus, Trash2 } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router'
import {
  useAddMilestone,
  useDeleteGoal,
  useDeleteMilestone,
  useGoals,
  useHabits,
} from '@/api/queries'
import type { Goal } from '@/api/types'
import {
  ConfirmDialog,
  EmptyState,
  HabitIcon,
  Meter,
  PageHeader,
  QueryView,
} from '@/components/common'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { formatFull, formatShort } from '@/lib/date'
import { formatNumber } from '@/lib/format'
import { colorVar } from '@/lib/habit'
import { GoalFormDialog } from './goal-form'

export default function GoalsPage() {
  const goals = useGoals()
  const habits = useHabits()
  const canCreate = habits.data?.some((habit) => habit.is_active)
  const newGoal = (
    <GoalFormDialog>
      <Button>
        <Plus /> New goal
      </Button>
    </GoalFormDialog>
  )
  return (
    <>
      <PageHeader title="Goals" description="Longer targets, measured from the entries you log.">
        {canCreate && newGoal}
      </PageHeader>
      <QueryView query={goals}>
        {(data) =>
          data.length ? (
            <GoalSections goals={data} />
          ) : (
            <EmptyState
              icon={Flag}
              title="No goals yet"
              action={
                canCreate ? (
                  newGoal
                ) : (
                  <Button asChild>
                    <Link to="/habits">Create a habit first</Link>
                  </Button>
                )
              }
            >
              For example: complete 100 workouts, hold a 30-day streak, or exercise four times a
              week for two months.
            </EmptyState>
          )
        }
      </QueryView>
    </>
  )
}

const SECTIONS: { status: Goal['status']; title: string }[] = [
  { status: 'active', title: 'In progress' },
  { status: 'overdue', title: 'Past their deadline' },
  { status: 'achieved', title: 'Achieved' },
]

function GoalSections({ goals }: { goals: Goal[] }) {
  return (
    <div className="space-y-8">
      {SECTIONS.map(({ status, title }) => {
        const group = goals.filter((goal) => goal.status === status)
        if (!group.length) return null
        return (
          <section key={status}>
            <h2 className="mb-3 text-sm font-medium text-muted-foreground">{title}</h2>
            <div className="grid items-start gap-4 lg:grid-cols-2">
              {group.map((goal) => (
                <GoalCard key={goal.id} goal={goal} />
              ))}
            </div>
          </section>
        )
      })}
    </div>
  )
}

function describePace(goal: Goal): string | null {
  if (goal.status === 'achieved') return `Reached on ${formatFull(goal.achieved_on!)}.`
  const deadline = goal.deadline ? `Deadline ${formatFull(goal.deadline)}. ` : ''
  if (goal.status === 'overdue' || !goal.projected_on) return deadline || null
  const late = goal.deadline && goal.projected_on > goal.deadline
  return `${deadline}At your average pace: ${formatFull(goal.projected_on)}${late ? ', after the deadline' : ''}.`
}

function describeCurrent(goal: Goal): string | null {
  if (goal.current_period_value == null || goal.status === 'achieved') return null
  const current = formatNumber(goal.current_period_value)
  if (goal.goal_type === 'weekly_sessions') {
    return `This week: ${current} of ${formatNumber(goal.target_value)} sessions.`
  }
  if (goal.goal_type === 'daily_value') {
    return `Today: ${current} of ${formatNumber(goal.target_value)} ${goal.period_unit}.`
  }
  return `Running streak: ${current}.`
}

function GoalCard({ goal }: { goal: Goal }) {
  const [editing, setEditing] = useState(false)
  const [deleting, setDeleting] = useState(false)
  const remove = useDeleteGoal()
  return (
    <article className="rounded-xl border bg-card p-5">
      <div className="flex items-start gap-3">
        <HabitIcon icon={goal.habit_icon} color={goal.habit_color} />
        <div className="min-w-0 flex-1">
          <h3 className="font-semibold text-pretty break-words">{goal.title}</h3>
          <Link
            to={`/habits/${goal.habit_id}`}
            className="text-sm text-muted-foreground hover:underline"
          >
            {goal.habit_name}, since {formatShort(goal.start_date)}
          </Link>
        </div>
        <Button
          variant="ghost"
          size="icon-sm"
          aria-label={`Edit ${goal.title}`}
          onClick={() => setEditing(true)}
        >
          <Pencil />
        </Button>
        <Button
          variant="ghost"
          size="icon-sm"
          aria-label={`Delete ${goal.title}`}
          onClick={() => setDeleting(true)}
        >
          <Trash2 />
        </Button>
      </div>

      <div className="mt-5 flex items-baseline justify-between gap-3">
        <p>
          <span className="text-3xl font-semibold tracking-tight">{formatNumber(goal.value)}</span>
          <span className="text-muted-foreground">
            {' '}
            of {formatNumber(goal.required)} {goal.progress_unit}
          </span>
        </p>
        <span className="font-semibold">{Math.floor(goal.percent)}%</span>
      </div>
      <Meter
        value={goal.percent}
        color={colorVar(goal.habit_color)}
        label={`${goal.title}, progress`}
        className="mt-2"
      />
      <p className="mt-3 text-sm text-pretty text-muted-foreground">
        {[describeCurrent(goal), describePace(goal)].filter(Boolean).join(' ')}
      </p>

      <Milestones goal={goal} />

      <GoalFormDialog goal={goal} open={editing} onOpenChange={setEditing} />
      <ConfirmDialog
        open={deleting}
        onOpenChange={setDeleting}
        title={`Delete "${goal.title}"?`}
        description="The goal and its milestones are removed. Your entries are kept."
        confirmLabel="Delete goal"
        onConfirm={() => remove.mutate(goal.id)}
      />
    </article>
  )
}

function Milestones({ goal }: { goal: Goal }) {
  const [adding, setAdding] = useState(false)
  const [title, setTitle] = useState('')
  const [target, setTarget] = useState('')
  const add = useAddMilestone(goal.id)
  const remove = useDeleteMilestone(goal.id)
  const value = Number(target)
  const valid = title.trim() !== '' && value > 0 && value <= goal.required

  return (
    <div className="mt-4 border-t pt-4">
      <div className="flex items-center justify-between">
        <h4 className="text-sm font-medium">Milestones</h4>
        {goal.status === 'active' && !adding && (
          <Button variant="ghost" size="sm" onClick={() => setAdding(true)}>
            <Plus /> Add
          </Button>
        )}
      </div>
      <ol className="mt-1.5 space-y-1">
        {goal.milestones.map((milestone) => (
          <li key={milestone.id} className="group flex items-center gap-2.5 text-sm">
            <span
              aria-hidden
              className="size-2.5 shrink-0 rounded-full border-2"
              style={
                milestone.reached_on
                  ? {
                      background: colorVar(goal.habit_color),
                      borderColor: colorVar(goal.habit_color),
                    }
                  : { borderColor: 'var(--input)' }
              }
            />
            <span className="w-14 font-medium tabular-nums">
              {formatNumber(milestone.target_value)}
            </span>
            <span className="min-w-0 flex-1 truncate">{milestone.title}</span>
            <span className="text-muted-foreground">
              {milestone.reached_on ? formatShort(milestone.reached_on) : 'To reach'}
            </span>
            <Button
              variant="ghost"
              size="icon-xs"
              className="text-muted-foreground"
              aria-label={`Remove milestone ${milestone.title}`}
              disabled={remove.isPending}
              onClick={() => remove.mutate(milestone.id)}
            >
              <Trash2 />
            </Button>
          </li>
        ))}
      </ol>
      {adding && (
        <form
          className="mt-3 flex flex-wrap gap-2"
          onSubmit={(event) => {
            event.preventDefault()
            if (!valid) return
            add.mutate(
              { title: title.trim(), target_value: value },
              {
                onSuccess: () => {
                  setAdding(false)
                  setTitle('')
                  setTarget('')
                },
              },
            )
          }}
        >
          <Input
            aria-label="Milestone name"
            placeholder="First month"
            maxLength={120}
            className="min-w-32 flex-1"
            value={title}
            onChange={(event) => setTitle(event.target.value)}
          />
          <Input
            type="number"
            step="any"
            min={0}
            max={goal.required}
            aria-label={`Value, in ${goal.progress_unit}`}
            placeholder={`≤ ${formatNumber(goal.required)}`}
            className="w-24"
            value={target}
            onChange={(event) => setTarget(event.target.value)}
          />
          <Button type="submit" disabled={!valid || add.isPending}>
            Add
          </Button>
          <Button type="button" variant="ghost" onClick={() => setAdding(false)}>
            Cancel
          </Button>
        </form>
      )}
    </div>
  )
}
