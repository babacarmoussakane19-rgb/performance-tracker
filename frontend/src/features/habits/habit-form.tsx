import { zodResolver } from '@hookform/resolvers/zod'
import { cn } from 'cn'
import { type ReactNode, useState } from 'react'
import { Controller, useForm, type UseFormReturn } from 'react-hook-form'
import { toast } from 'sonner'
import { z } from 'zod'
import { useCategories, useSaveHabit } from '@/api/queries'
import type { Color, Frequency, Habit, HabitType } from '@/api/types'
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
import { Switch } from '@/components/ui/switch'
import { Textarea } from '@/components/ui/textarea'
import { useToday } from '@/hooks/use-user'
import { WEEKDAYS } from '@/lib/format'
import { COLORS, colorVar, HABIT_TYPES, ICONS } from '@/lib/habit'

const NO_CATEGORY = 'none'

const schema = z
  .object({
    name: z.string().trim().min(1, 'Give the habit a name').max(100),
    description: z.string().max(1000),
    category: z.string(),
    icon: z.string(),
    color: z.custom<Color>(),
    habit_type: z.custom<HabitType>(),
    unit: z.string().trim().max(30),
    frequency: z.custom<Frequency>(),
    weekdays: z.array(z.number()),
    times_per_week: z.number('Enter a number').int().min(1, 'At least 1').max(7, 'At most 7'),
    target_value: z
      .number('Enter a number')
      .positive('Must be above 0')
      .max(1_000_000, 'This is too high')
      .multipleOf(0.01, 'Use at most 2 decimals'),
    threshold: z
      .number('Enter a number')
      .int('Use a whole number')
      .min(10, 'At least 10%')
      .max(100, 'At most 100%'),
    start_date: z.string().min(1, 'Choose a date'),
    reminder_enabled: z.boolean(),
    reminder_time: z.string(),
  })
  .superRefine((values, context) => {
    const issue = (path: string, message: string) =>
      context.addIssue({ code: 'custom', path: [path], message })
    if (values.frequency === 'weekdays' && !values.weekdays.length) {
      issue('weekdays', 'Choose at least one day')
    }
    if (values.habit_type === 'rating' && values.target_value > 10) {
      issue('target_value', 'A rating goes up to 10')
    }
    if (values.reminder_enabled && !values.reminder_time) {
      issue('reminder_time', 'Choose a time')
    }
  })

type Values = z.infer<typeof schema>
type Form = UseFormReturn<Values>

const DEFAULTS: Record<HabitType, { unit: string; target_value: number }> = {
  boolean: { unit: '', target_value: 1 },
  quantitative: { unit: 'pages', target_value: 20 },
  duration: { unit: 'minutes', target_value: 30 },
  count: { unit: 'sessions', target_value: 1 },
  rating: { unit: '/10', target_value: 7 },
}

function initialValues(habit: Habit | undefined, today: string): Values {
  if (!habit) {
    return {
      name: '',
      description: '',
      category: NO_CATEGORY,
      icon: 'target',
      color: 'blue',
      habit_type: 'boolean',
      ...DEFAULTS.boolean,
      frequency: 'daily',
      weekdays: [0, 1, 2, 3, 4],
      times_per_week: 3,
      threshold: 100,
      start_date: today,
      reminder_enabled: false,
      reminder_time: '',
    }
  }
  const { schedule } = habit
  return {
    name: habit.name,
    description: habit.description,
    category: habit.category ? String(habit.category.id) : NO_CATEGORY,
    icon: habit.icon,
    color: habit.color,
    habit_type: habit.habit_type,
    unit: habit.unit,
    frequency: schedule.frequency,
    weekdays: schedule.weekdays ?? [0, 1, 2, 3, 4],
    times_per_week: schedule.times_per_week ?? 3,
    target_value: schedule.target_value,
    threshold: Math.round(schedule.completion_threshold * 100),
    start_date: habit.start_date,
    reminder_enabled: habit.reminder_enabled,
    reminder_time: habit.reminder_time?.slice(0, 5) ?? '',
  }
}

/** Uncontrolled with `children` as the trigger, or controlled with `open`. */
export function HabitFormDialog({
  habit,
  children,
  open: controlled,
  onOpenChange,
}: {
  habit?: Habit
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
      <DialogContent className="max-h-[92dvh] overflow-y-auto sm:max-w-xl">
        <DialogHeader>
          <DialogTitle>{habit ? `Edit ${habit.name}` : 'New habit'}</DialogTitle>
          <DialogDescription>
            {habit
              ? 'A new schedule or target applies from today. Earlier days keep the one they had.'
              : 'Say what you want to measure, and how often.'}
          </DialogDescription>
        </DialogHeader>
        <HabitForm habit={habit} onDone={() => setOpen(false)} />
      </DialogContent>
    </Dialog>
  )
}

function HabitForm({ habit, onDone }: { habit?: Habit; onDone: () => void }) {
  const today = useToday()
  const categories = useCategories()
  const save = useSaveHabit(habit?.id)
  const form = useForm<Values>({
    resolver: zodResolver(schema),
    defaultValues: initialValues(habit, today),
  })
  const { register, control, watch, setValue, formState } = form
  const { errors } = formState
  const [type, color, reminder] = watch(['habit_type', 'color', 'reminder_enabled'])

  const changeType = (next: HabitType) => {
    setValue('habit_type', next)
    setValue('unit', DEFAULTS[next].unit)
    setValue('target_value', DEFAULTS[next].target_value)
    if (next === 'boolean') setValue('threshold', 100)
    const summable = next !== 'boolean' && next !== 'rating'
    if (!summable && form.getValues('frequency') === 'weekly_total') setValue('frequency', 'daily')
  }

  const submit = form.handleSubmit((values) => {
    const payload = {
      name: values.name,
      description: values.description.trim(),
      category_id: values.category === NO_CATEGORY ? null : Number(values.category),
      icon: values.icon,
      color: values.color,
      habit_type: values.habit_type,
      unit: values.unit,
      schedule: {
        frequency: values.frequency,
        weekdays: values.frequency === 'weekdays' ? values.weekdays : null,
        times_per_week: values.frequency === 'times_per_week' ? values.times_per_week : null,
        target_value: values.target_value,
        completion_threshold: values.threshold / 100,
      },
      reminder_enabled: values.reminder_enabled,
      reminder_time: values.reminder_time || null,
    }
    save.mutate(habit ? payload : { ...payload, start_date: values.start_date }, {
      onSuccess: onDone,
    })
  })

  return (
    <form onSubmit={(event) => void submit(event)} noValidate className="space-y-5">
      <Field label="Name" htmlFor="habit-name" error={errors.name?.message}>
        <Input
          id="habit-name"
          placeholder="Read before bed"
          aria-invalid={!!errors.name}
          {...register('name')}
        />
      </Field>

      <Field
        label="How do you measure it?"
        hint={habit?.has_entries ? 'The type is fixed once a habit has entries.' : undefined}
      >
        <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
          {HABIT_TYPES.map((option) => (
            <button
              key={option.value}
              type="button"
              aria-pressed={option.value === type}
              disabled={habit?.has_entries && option.value !== type}
              onClick={() => option.value !== type && changeType(option.value)}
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

      <ScheduleFields form={form} lockUnit={!!habit?.has_entries} />

      <div className="grid gap-4 sm:grid-cols-2">
        <Field label="Category" htmlFor="habit-category">
          <Controller
            control={control}
            name="category"
            render={({ field }) => (
              <Select value={field.value} onValueChange={field.onChange}>
                <SelectTrigger id="habit-category" className="w-full">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value={NO_CATEGORY}>No category</SelectItem>
                  {categories.data?.map((category) => (
                    <SelectItem key={category.id} value={String(category.id)}>
                      {category.name}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            )}
          />
        </Field>
        {!habit && (
          <Field label="Start date" htmlFor="habit-start" error={errors.start_date?.message}>
            <Input id="habit-start" type="date" max={today} {...register('start_date')} />
          </Field>
        )}
      </div>

      <Field label="Colour">
        <ColorPicker value={color} onChange={(next) => setValue('color', next)} />
      </Field>
      <Field label="Icon">
        <Controller
          control={control}
          name="icon"
          render={({ field }) => (
            <div role="group" aria-label="Icon" className="flex flex-wrap gap-1">
              {Object.entries(ICONS).map(([name, Icon]) => (
                <button
                  key={name}
                  type="button"
                  aria-label={`${name.replace('-', ' ')} icon`}
                  aria-pressed={field.value === name}
                  onClick={() => field.onChange(name)}
                  className={cn(
                    'grid size-9 place-items-center rounded-md text-muted-foreground outline-none hover:bg-muted focus-visible:ring-[3px] focus-visible:ring-ring/50',
                    field.value === name && 'bg-accent text-foreground ring-1 ring-primary',
                  )}
                >
                  <Icon className="size-[18px]" />
                </button>
              ))}
            </div>
          )}
        />
      </Field>

      <Field label="Description" htmlFor="habit-description">
        <Textarea
          id="habit-description"
          rows={2}
          placeholder="Optional"
          {...register('description')}
        />
      </Field>

      <div className="flex flex-wrap items-start justify-between gap-3 rounded-lg border p-3">
        <label htmlFor="habit-reminder" className="min-w-0 flex-1 text-sm">
          <span className="font-medium">Reminder</span>
          <span className="block text-muted-foreground">
            Shown while the app is open in a browser tab.
          </span>
        </label>
        {reminder && (
          <div>
            <Input
              type="time"
              aria-label="Reminder time"
              aria-invalid={!!errors.reminder_time}
              className="w-32"
              {...register('reminder_time')}
            />
            {errors.reminder_time && (
              <p role="alert" className="mt-1 text-sm text-bad">
                {errors.reminder_time.message}
              </p>
            )}
          </div>
        )}
        <Controller
          control={control}
          name="reminder_enabled"
          render={({ field }) => (
            <Switch
              id="habit-reminder"
              className="mt-2"
              checked={field.value}
              onCheckedChange={(checked) => {
                field.onChange(checked)
                if (checked) void askForNotifications()
              }}
            />
          )}
        />
      </div>

      <FormError error={save.error} />
      <DialogFooter>
        <Button type="button" variant="outline" onClick={onDone}>
          Cancel
        </Button>
        <Button type="submit" disabled={save.isPending}>
          {habit ? 'Save changes' : 'Create habit'}
        </Button>
      </DialogFooter>
    </form>
  )
}

async function askForNotifications() {
  if (!('Notification' in window) || Notification.permission === 'granted') return
  const permission = await Notification.requestPermission()
  if (permission === 'denied') {
    toast.info('Browser notifications are blocked. Reminders will show inside the app.')
  }
}

const FREQUENCIES: { value: Frequency; label: string }[] = [
  { value: 'daily', label: 'Every day' },
  { value: 'weekdays', label: 'On chosen weekdays' },
  { value: 'times_per_week', label: 'Several times a week' },
  { value: 'weekly_total', label: 'A total per week' },
]

function ScheduleFields({ form, lockUnit }: { form: Form; lockUnit: boolean }) {
  const { register, control, watch, formState } = form
  const { errors } = formState
  const [type, frequency, unit] = watch(['habit_type', 'frequency', 'unit'])
  const summable = type !== 'boolean' && type !== 'rating'
  const weekly = frequency === 'weekly_total'
  return (
    <>
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label="How often?" htmlFor="habit-frequency">
          <Controller
            control={control}
            name="frequency"
            render={({ field }) => (
              <Select value={field.value} onValueChange={field.onChange}>
                <SelectTrigger id="habit-frequency" className="w-full">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  {FREQUENCIES.filter((option) => summable || option.value !== 'weekly_total').map(
                    (option) => (
                      <SelectItem key={option.value} value={option.value}>
                        {option.label}
                      </SelectItem>
                    ),
                  )}
                </SelectContent>
              </Select>
            )}
          />
        </Field>
        {frequency === 'times_per_week' && (
          <Field label="Days per week" htmlFor="habit-times" error={errors.times_per_week?.message}>
            <Input
              id="habit-times"
              type="number"
              min={1}
              max={7}
              {...register('times_per_week', { valueAsNumber: true })}
            />
          </Field>
        )}
      </div>

      {frequency === 'weekdays' && (
        <Field label="Days" error={errors.weekdays?.message}>
          <Controller
            control={control}
            name="weekdays"
            render={({ field }) => (
              <div role="group" aria-label="Days" className="grid grid-cols-7 gap-1">
                {WEEKDAYS.map((name, day) => {
                  const selected = field.value.includes(day)
                  return (
                    <button
                      key={name}
                      type="button"
                      aria-pressed={selected}
                      onClick={() =>
                        field.onChange(
                          selected
                            ? field.value.filter((other) => other !== day)
                            : [...field.value, day],
                        )
                      }
                      className={cn(
                        'rounded-md border py-2 text-sm outline-none hover:bg-muted focus-visible:ring-[3px] focus-visible:ring-ring/50',
                        selected &&
                          'border-primary bg-primary text-primary-foreground hover:bg-primary/90',
                      )}
                    >
                      {name}
                    </button>
                  )
                })}
              </div>
            )}
          />
        </Field>
      )}

      {type !== 'boolean' && (
        <div className="grid gap-4 sm:grid-cols-3">
          <Field
            label={weekly ? 'Target per week' : 'Target per day'}
            htmlFor="habit-target"
            error={errors.target_value?.message}
          >
            <Input
              id="habit-target"
              type="number"
              step="any"
              min={0}
              {...register('target_value', { valueAsNumber: true })}
            />
          </Field>
          {type !== 'rating' && (
            <Field label="Unit" htmlFor="habit-unit" error={errors.unit?.message}>
              {type === 'duration' ? (
                <Controller
                  control={control}
                  name="unit"
                  render={({ field }) => (
                    <Select value={field.value} onValueChange={field.onChange} disabled={lockUnit}>
                      <SelectTrigger id="habit-unit" className="w-full">
                        <SelectValue />
                      </SelectTrigger>
                      <SelectContent>
                        <SelectItem value="minutes">minutes</SelectItem>
                        <SelectItem value="hours">hours</SelectItem>
                      </SelectContent>
                    </Select>
                  )}
                />
              ) : (
                <Input id="habit-unit" placeholder="pages" {...register('unit')} />
              )}
            </Field>
          )}
          <Field
            label="Counts as done from"
            htmlFor="habit-threshold"
            error={errors.threshold?.message}
          >
            <div className="relative">
              <Input
                id="habit-threshold"
                type="number"
                min={10}
                max={100}
                step={5}
                className="pr-8"
                {...register('threshold', { valueAsNumber: true })}
              />
              <span className="pointer-events-none absolute inset-y-0 right-3 flex items-center text-sm text-muted-foreground">
                %
              </span>
            </div>
          </Field>
          <p className="text-sm text-pretty text-muted-foreground sm:col-span-3">
            Partial {unit && unit !== '/10' ? unit : 'progress'} always counts towards completion.
            Streaks need the share you set here.
          </p>
        </div>
      )}
    </>
  )
}

export function ColorPicker({
  value,
  onChange,
}: {
  value: Color
  onChange: (color: Color) => void
}) {
  return (
    <div role="group" aria-label="Colour" className="flex flex-wrap gap-2">
      {COLORS.map((color) => (
        <button
          key={color}
          type="button"
          aria-label={color}
          aria-pressed={color === value}
          onClick={() => onChange(color)}
          style={{ background: colorVar(color) }}
          className={cn(
            'size-7 rounded-full ring-offset-2 ring-offset-background outline-none focus-visible:ring-2 focus-visible:ring-ring',
            color === value && 'ring-2 ring-foreground',
          )}
        />
      ))}
    </div>
  )
}
