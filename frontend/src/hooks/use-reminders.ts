import { useEffect, useRef } from 'react'
import { toast } from 'sonner'
import { useHabits, useTrackingDay } from '@/api/queries'
import { useToday, useUser } from './use-user'

const CHECK_EVERY_MS = 20_000

/**
 * Reminds about habits that are still open at their reminder time.
 * Runs only while the app is open in a tab: there is no push server.
 */
export function useReminders() {
  const { timezone } = useUser()
  const today = useToday()
  const { data: habits } = useHabits()
  const { data: tracking } = useTrackingDay(today)
  const reminded = useRef(new Set<string>())

  useEffect(() => {
    const check = () => {
      const time = new Intl.DateTimeFormat('en-GB', {
        timeZone: timezone,
        hour: '2-digit',
        minute: '2-digit',
      }).format(new Date())
      for (const habit of habits ?? []) {
        const key = `${today}|${habit.id}|${time}`
        if (!habit.is_active || !habit.reminder_enabled || reminded.current.has(key)) continue
        if (habit.reminder_time?.slice(0, 5) !== time) continue
        const item = tracking?.items.find((candidate) => candidate.habit_id === habit.id)
        if (!item || item.is_successful) continue
        reminded.current.add(key)
        if ('Notification' in window && Notification.permission === 'granted') {
          new Notification(habit.name, { body: 'Still open for today.', tag: key })
        } else {
          toast.info(`${habit.name} is still open for today`, { duration: 15_000 })
        }
      }
    }
    check()
    const timer = setInterval(check, CHECK_EVERY_MS)
    return () => clearInterval(timer)
  }, [habits, tracking, today, timezone])
}
