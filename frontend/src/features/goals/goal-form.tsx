import { zodResolver } from '@hookform/resolvers/zod'
import { cn } from 'cn'
import { type ReactNode, useState } from 'react'
import { Controller, useForm } from 'react-hook-form'
import { z } from 'zod'
import { useCreateGoal, useHabits, useUpdateGoal } from '@/api/queries'
import type { Goal, GoalType, Habit } from '@/api/types'
import { Field, FormError } from '@/components/common'
import { Button } from '@/components/ui/button'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import { useToday } from '@/hooks/use-user'
import { GOAL_TYPES } from '@/lib/habit'

const isRecurring = (type: GoalType) => type === 'weekly_sessions' || type === 'daily_value'
const needsAmount = (type: GoalType) => type === 'total_value' || type === 'daily_value'

const schema = z
  .object({
    habit_id: z.string().min(1, 'Choose a habit'),
    goal_type: z.custom<GoalType>(),
    title: z.string().trim().min(1, 'Give the goal a name').max(120),
    target_value: z.number('Enter a number').positive('Must be above 0').max(1_000_000),
    target_periods: z.number('Enter a number').int().min(1, 'At least 1').max(3650),
    start_date: z.string().min(1, 'Choose a date'),
    deadline: z.string(),
  })
  .superRefine((values, context) => {
    const issue = (path: string, message: string) =>
      context.addIssue({ code: 'custom', path: [path], message })
    if (!needsAmount(values.goal_type) && !Number.isInteger(values.target_value)) {
      issue('target_value', 'Use a whole number')
    }
    if (values.goal_type === 'weekly_sessions' && values.target_value > 7) {
      issue('target_value', 'At most 7 a week')
    }
    if (values.deadline && values.deadline < values.start_date) {
      issue('deadline', 'Must come after the start')
    }
  })

type Values = z.infer<typeof schema>

const DEFAULT_TARGETS: Record<GoalType, number> = {
  total_sessions: 100,
  total_value: 1000,
  streak: 30,
  weekly_sessions: 4,
  daily_value: 20,
}

function targetLabel(type: GoalType, habit: Habit | undefined): string {
  const unit = habit?.unit || 'units'
  const weekly =
    habit?.schedule.frequency === 'times_per_week' || habit?.schedule.frequency === 'weekly_total'
  return {
    total_sessions: 'Sessions',
    total_value: `Total ${unit}`,
    streak: weekly ? 'Weeks in a row' : 'Days in a row',
    weekly_sessions: 'Sessions per week',
    daily_value: `${unit} per day`,
  }[type]
}

export function GoalFormDialog({
  goal,
  children,
  open: controlled,
  onOpenChange,
}: {
  goal?: Goal
  children?: ReactNode
  open?: boolean
  onOpenChange?: (open: boolean) => void
}) {
  const [own, setOwn] = useState(false)
  const open = controlled ?? own
  const setOpen = onOpenChange ?? setOwn
  return (
    <Dialog open={open} onOpenChange={setOpen}>
      {children && <DialogTrigger asChild>{children}</DialogTrigger>}
      <DialogContent className="max-h-[92dvh] overflow-y-auto sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>{goal ? 'Edit goal' : 'New goal'}</DialogTitle>
          <DialogDescription>
            {goal
              ? 'Changing the size of the goal resets its milestones.'
              : 'Progress is counted from the entries of one habit.'}
          </DialogDescription>
        </DialogHeader>
        <GoalForm goal={goal} onDone={() => setOpen(false)} />
      </DialogContent>
    </Dialog>
  )
}

function GoalForm({ goal, onDone }: { goal?: Goal; onDone: () => void }) {
  const today = useToday()
  const habits = useHabits()
  const create = useCreateGoal()
  const update = useUpdateGoal(goal?.id ?? 0)
  const { register, control, watch, setValue, getValues, handleSubmit, formState } =
    useForm<Values>({
      resolver: zodResolver(schema),
      defaultValues: {
        habit_id: goal ? String(goal.habit_id) : '',
        goal_type: goal?.goal_type ?? 'total_sessions',
        title: goal?.title ?? '',
        target_value: goal?.target_value ?? DEFAULT_TARGETS.total_sessions,
        target_periods: goal?.target_periods ?? 8,
        start_date: goal?.start_date ?? today,
        deadline: goal?.deadline ?? '',
      },
    })
  const { errors } = formState
  const [habitId, type] = watch(['habit_id', 'goal_type'])
  const habit = habits.data?.find((candidate) => String(candidate.id) === habitId)
  const hasAmount = !habit || !['boolean', 'rating'].includes(habit.habit_type)

  const changeType = (next: GoalType) => {
    setValue('goal_type', next)
    setValue('target_value', DEFAULT_TARGETS[next])
    setValue('target_periods', next === 'daily_value' ? 30 : 8)
  }

  const submit = handleSubmit((values) => {
    const payload = {
      title: values.title,
      target_value: values.target_value,
      target_periods: isRecurring(values.goal_type) ? values.target_periods : null,
      start_date: values.start_date,
      deadline: values.deadline || null,
    }
    if (goal) update.mutate(payload, { onSuccess: onDone })
    else {
      create.mutate(
        { ...payload, habit_id: Number(values.habit_id), goal_type: values.goal_type },
        { onSuccess: onDone },
      )
    }
  })

  return (
    <form onSubmit={(event) => void submit(event)} noValidate className="space-y-5">
      {!goal && (
        <>
          <Field label="Habit" htmlFor="goal-habit" error={errors.habit_id?.message}>
            <Controller
              control={control}
              name="habit_id"
              render={({ field }) => (
                <Select
                  value={field.value}
                  onValueChange={(next) => {
                    field.onChange(next)
                    const chosen = habits.data?.find((h) => String(h.id) === next)
                    const cannotAdd = chosen && ['boolean', 'rating'].includes(chosen.habit_type)
                    if (cannotAdd && needsAmount(getValues('goal_type'))) {
                      changeType('total_sessions')
                    }
                  }}
                >
                  <SelectTrigger
                    id="goal-habit"
                    className="w-full"
                    aria-invalid={!!errors.habit_id}
                  >
                    <SelectValue placeholder="Choose a habit" />
                  </SelectTrigger>
                  <SelectContent>
                    {habits.data
                      ?.filter((candidate) => candidate.is_active)
                      .map((candidate) => (
                        <SelectItem key={candidate.id} value={String(candidate.id)}>
                          {candidate.name}
                        </SelectItem>
                      ))}
                  </SelectContent>
                </Select>
              )}
            />
          </Field>
          <Field
            label="Kind of goal"
            hint={hasAmount ? undefined : 'Amounts need a habit that records a quantity.'}
          >
            <div className="grid grid-cols-2 gap-2">
              {GOAL_TYPES.map((option) => (
                <button
                  key={option.value}
                  type="button"
                  aria-pressed={option.value === type}
                  disabled={needsAmount(option.value) && !hasAmount}
                  onClick={() => changeType(option.value)}
                  className={cn(
                    'rounded-lg border p-2.5 text-left text-sm transition-colors outline-none hover:bg-muted focus-visible:ring-[3px] focus-visible:ring-ring/50 disabled:pointer-events-none disabled:opacity-45',
                    option.value === type && 'border-primary bg-accent',
                  )}
                >
                  <span className="font-medium">{option.label}</span>
                  <span className="block text-xs text-muted-foreground">{option.hint}</span>
                </button>
              ))}
            </div>
          </Field>
        </>
      )}
      <Field label="Name" htmlFor="goal-title" error={errors.title?.message}>
        <Input
          id="goal-title"
          placeholder={GOAL_TYPES.find((option) => option.value === type)?.hint}
          aria-invalid={!!errors.title}
          {...register('title')}
        />
      </Field>
      <div className="grid gap-4 sm:grid-cols-2">
        <Field
          label={targetLabel(type, habit)}
          htmlFor="goal-target"
          error={errors.target_value?.message}
        >
          <Input
            id="goal-target"
            type="number"
            step="any"
            min={0}
            {...register('target_value', { valueAsNumber: true })}
          />
        </Field>
        {isRecurring(type) && (
          <Field
            label={type === 'weekly_sessions' ? 'For how many weeks' : 'On how many days'}
            htmlFor="goal-periods"
            error={errors.target_periods?.message}
          >
            <Input
              id="goal-periods"
              type="number"
              min={1}
              {...register('target_periods', { valueAsNumber: true })}
            />
          </Field>
        )}
      </div>
      <div className="grid gap-4 sm:grid-cols-2">
        <Field
          label="Count from"
          htmlFor="goal-start"
          hint="An earlier date includes past entries."
          error={errors.start_date?.message}
        >
          <Input id="goal-start" type="date" max={today} {...register('start_date')} />
        </Field>
        <Field
          label="Deadline"
          htmlFor="goal-deadline"
          hint="Optional"
          error={errors.deadline?.message}
        >
          <Input id="goal-deadline" type="date" {...register('deadline')} />
        </Field>
      </div>
      <FormError error={create.error ?? update.error} />
      <DialogFooter>
        <Button type="button" variant="outline" onClick={onDone}>
          Cancel
        </Button>
        <Button type="submit" disabled={create.isPending || update.isPending}>
          {goal ? 'Save changes' : 'Create goal'}
        </Button>
      </DialogFooter>
    </form>
  )
}
