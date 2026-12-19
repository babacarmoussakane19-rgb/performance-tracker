/**
 * Calendar dates travel as "YYYY-MM-DD" strings. They are only turned into Date
 * objects at UTC midnight, so no local timezone can shift them by a day.
 */
const DAY_MS = 86_400_000

const toUtc = (day: string) => new Date(`${day}T00:00:00Z`)
const toDay = (date: Date) => date.toISOString().slice(0, 10)

export const addDays = (day: string, count: number) =>
  toDay(new Date(toUtc(day).getTime() + count * DAY_MS))

export const daysBetween = (start: string, end: string) =>
  Math.round((toUtc(end).getTime() - toUtc(start).getTime()) / DAY_MS)

/** 0 = Monday ... 6 = Sunday, as in the API. */
export const weekdayOf = (day: string) => (toUtc(day).getUTCDay() + 6) % 7

/** The date it is right now in the user's timezone. */
export const todayIn = (timezone: string, now = new Date()) =>
  new Intl.DateTimeFormat('en-CA', {
    timeZone: timezone,
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).format(now)

export const isDay = (value: string | undefined): value is string =>
  !!value && /^\d{4}-\d{2}-\d{2}$/.test(value) && !Number.isNaN(toUtc(value).getTime())

const formatter = (options: Intl.DateTimeFormatOptions) => {
  const format = new Intl.DateTimeFormat('en-GB', { ...options, timeZone: 'UTC' })
  return (day: string) => format.format(toUtc(day))
}

export const formatShort = formatter({ day: 'numeric', month: 'short' })
export const formatFull = formatter({ day: 'numeric', month: 'short', year: 'numeric' })
export const formatLong = formatter({ weekday: 'long', day: 'numeric', month: 'long' })
export const formatWeekday = formatter({ weekday: 'short' })
export const formatMonth = formatter({ month: 'long', year: 'numeric' })
export const formatMonthShort = formatter({ month: 'short' })

export function formatRelative(day: string, today: string): string {
  if (day === today) return 'Today'
  if (day === addDays(today, -1)) return 'Yesterday'
  return daysBetween(day, today) < 7 ? formatLong(day) : formatFull(day)
}

export const formatRange = (start: string, end: string) =>
  `${formatShort(start)} to ${formatFull(end)}`
