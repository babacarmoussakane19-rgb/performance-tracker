import { CircleCheck, CircleDashed } from 'lucide-react'
import { Link } from 'react-router'
import type { HistoryEntry } from '@/api/types'
import { HabitIcon } from '@/components/common'
import { formatRelative } from '@/lib/date'
import { formatValue } from '@/lib/format'

function Outcome({ entry }: { entry: HistoryEntry }) {
  return (
    <span className="flex items-center gap-1.5 tabular-nums">
      {formatValue(entry.value, entry.habit_type, entry.unit)}
      {entry.is_successful ? (
        <CircleCheck className="size-4 text-good" aria-label="Target reached" />
      ) : (
        <CircleDashed className="size-4 text-muted-foreground" aria-label="Below target" />
      )}
    </span>
  )
}

/** Entries of a single habit: one line per day. */
export function HabitHistory({ entries, today }: { entries: HistoryEntry[]; today: string }) {
  return (
    <ul className="divide-y text-sm">
      {entries.map((entry) => (
        <li key={entry.entry_date} className="flex items-start justify-between gap-4 py-2.5">
          <div className="min-w-0">
            <Link to={`/track/${entry.entry_date}`} className="font-medium hover:underline">
              {formatRelative(entry.entry_date, today)}
            </Link>
            {entry.note && (
              <p className="mt-0.5 text-pretty break-words text-muted-foreground">{entry.note}</p>
            )}
          </div>
          <Outcome entry={entry} />
        </li>
      ))}
    </ul>
  )
}

/** Entries grouped by day. They arrive sorted, most recent first. */
export function HistoryList({ entries, today }: { entries: HistoryEntry[]; today: string }) {
  const days = new Map<string, HistoryEntry[]>()
  for (const entry of entries) {
    days.set(entry.entry_date, [...(days.get(entry.entry_date) ?? []), entry])
  }
  return (
    <div className="space-y-5">
      {[...days].map(([day, group]) => (
        <section key={day}>
          <h3 className="text-sm font-medium text-muted-foreground">
            <Link to={`/track/${day}`} className="hover:text-foreground hover:underline">
              {formatRelative(day, today)}
            </Link>
          </h3>
          <ul className="mt-2 space-y-2.5">
            {group.map((entry) => (
              <li key={entry.habit_id} className="flex items-start gap-3 text-sm">
                <HabitIcon icon={entry.icon} color={entry.color} size="sm" />
                <div className="min-w-0 flex-1 pt-1">
                  <span className="font-medium">{entry.habit_name}</span>
                  {entry.note && (
                    <p className="mt-0.5 text-pretty break-words text-muted-foreground">
                      {entry.note}
                    </p>
                  )}
                </div>
                <div className="pt-1">
                  <Outcome entry={entry} />
                </div>
              </li>
            ))}
          </ul>
        </section>
      ))}
    </div>
  )
}
