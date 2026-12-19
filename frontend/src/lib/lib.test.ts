import { describe, expect, it } from 'vitest'
import { addDays, daysBetween, formatRelative, isDay, todayIn, weekdayOf } from './date'
import { describeSchedule, formatMinutes, formatValue, rollingAverage, timeTicks } from './format'

describe('dates', () => {
  it('moves across months, years and clock changes', () => {
    expect(addDays('2026-03-01', -1)).toBe('2026-02-28')
    expect(addDays('2026-12-31', 1)).toBe('2027-01-01')
    expect(addDays('2026-03-28', 2)).toBe('2026-03-30')
    expect(daysBetween('2026-03-28', '2026-03-30')).toBe(2)
  })

  it('numbers weekdays like the API', () => {
    expect(weekdayOf('2026-03-16')).toBe(0)
    expect(weekdayOf('2026-03-22')).toBe(6)
  })

  it("uses the user's timezone for today", () => {
    const now = new Date('2026-03-18T23:30:00Z')
    expect(todayIn('America/New_York', now)).toBe('2026-03-18')
    expect(todayIn('Asia/Tokyo', now)).toBe('2026-03-19')
  })

  it('rejects malformed days', () => {
    expect(isDay('2026-03-18')).toBe(true)
    expect(isDay('2026-13-40')).toBe(false)
    expect(isDay(undefined)).toBe(false)
  })

  it('names recent days', () => {
    expect(formatRelative('2026-03-17', '2026-03-18')).toBe('Yesterday')
  })
})

describe('formatting', () => {
  it('writes durations', () => {
    expect(formatMinutes(45)).toBe('45 min')
    expect(formatMinutes(65)).toBe('1 h 05')
    expect(formatValue(1.5, 'duration', 'hours')).toBe('1 h 30')
  })

  it('puts time ticks on round durations', () => {
    expect(timeTicks(230)).toEqual([0, 60, 120, 180, 240])
    expect(timeTicks(45)).toEqual([0, 15, 30, 45])
    expect(timeTicks(0)).toEqual([0, 5])
  })

  it('describes schedules', () => {
    const base = { weekdays: null, times_per_week: null, target_value: 20 }
    const pages = { habit_type: 'quantitative' as const, unit: 'pages' }
    expect(describeSchedule({ ...pages, schedule: { ...base, frequency: 'daily' } })).toBe(
      '20 pages, every day',
    )
    expect(describeSchedule({ ...pages, schedule: { ...base, frequency: 'weekly_total' } })).toBe(
      '20 pages per week',
    )
  })

  it('averages only the days that were rated', () => {
    const day = (completion_rate: number | null) => ({
      day: '2026-03-01',
      scheduled: 1,
      completed: 0,
      minutes: 0,
      completion_rate,
    })
    expect(rollingAverage([day(100), day(null), day(50)], 2)).toBe(75)
    expect(rollingAverage([day(null)], 0)).toBeNull()
  })
})
