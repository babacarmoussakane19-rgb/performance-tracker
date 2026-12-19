import type { DaySummary, Frequency, Habit, HabitType } from '@/api/types'

export const formatPercent = (value: number | null | undefined) =>
  value == null ? '–' : `${Math.round(value)}%`

/** Up to two decimals, without trailing zeros. */
export const formatNumber = (value: number) =>
  value.toLocaleString('en-GB', { maximumFractionDigits: 2 })

export function formatMinutes(minutes: number): string {
  const total = Math.round(minutes)
  const hours = Math.floor(total / 60)
  const rest = total % 60
  if (!hours) return `${rest} min`
  return rest ? `${hours} h ${String(rest).padStart(2, '0')}` : `${hours} h`
}

export function formatValue(value: number, type: HabitType, unit: string): string {
  if (type === 'boolean') return value ? 'Done' : 'Not done'
  if (type === 'duration') return formatMinutes(unit === 'hours' ? value * 60 : value)
  if (type === 'rating') return `${formatNumber(value)}/10`
  return unit ? `${formatNumber(value)} ${unit}` : formatNumber(value)
}

export const pluralise = (count: number, word: string) =>
  `${formatNumber(count)} ${word}${count === 1 ? '' : 's'}`

export const WEEKDAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']

export function describeSchedule(habit: {
  habit_type: HabitType
  unit: string
  schedule: {
    frequency: Frequency
    weekdays: number[] | null
    times_per_week: number | null
    target_value: number
  }
}): string {
  const { frequency, weekdays, times_per_week, target_value } = habit.schedule
  const target =
    habit.habit_type === 'boolean' ? '' : formatValue(target_value, habit.habit_type, habit.unit)
  const when =
    frequency === 'daily'
      ? 'every day'
      : frequency === 'weekdays'
        ? (weekdays ?? []).map((day) => WEEKDAYS[day]).join(', ')
        : frequency === 'times_per_week'
          ? `${times_per_week} times a week`
          : 'per week'
  const text = target ? `${target}, ${when}`.replace(', per week', ' per week') : when
  return text.charAt(0).toUpperCase() + text.slice(1)
}

export const formatStreak = (streak: Habit['streak']) => pluralise(streak.current, streak.cadence)

export const describeStreak = (streak: Habit['streak']) =>
  streak.current ? `${streak.current}-${streak.cadence} streak` : 'No streak'

const TIME_STEPS = [5, 10, 15, 30, 60, 120, 180, 240, 300, 360, 600, 1200, 1800, 3000, 6000]

/** Axis ticks that fall on round durations: every 30 min or 2 h, never every 1 h 05. */
export function timeTicks(maxMinutes: number): number[] {
  const step =
    TIME_STEPS.find((candidate) => maxMinutes / candidate <= 4) ?? Math.ceil(maxMinutes / 4)
  const count = Math.max(1, Math.ceil(maxMinutes / step))
  return Array.from({ length: count + 1 }, (_, index) => index * step)
}

/** Mean of the rated days among the last seven, or null without any. */
export function rollingAverage(days: DaySummary[], index: number): number | null {
  const window = days
    .slice(Math.max(0, index - 6), index + 1)
    .flatMap((day) => (day.completion_rate == null ? [] : [day.completion_rate]))
  if (!window.length) return null
  return Math.round((window.reduce((sum, rate) => sum + rate, 0) / window.length) * 10) / 10
}
