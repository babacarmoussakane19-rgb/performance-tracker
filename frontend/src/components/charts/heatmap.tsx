import { cn } from 'cn'
import { useEffect, useRef } from 'react'
import { Link } from 'react-router'
import type { DaySummary } from '@/api/types'
import { formatLong, formatMonthShort } from '@/lib/date'
import { formatPercent } from '@/lib/format'

const level = (rate: number) =>
  rate === 0 ? 0 : rate < 40 ? 1 : rate < 70 ? 2 : rate < 100 ? 3 : 4

const describe = (day: DaySummary) =>
  day.completion_rate == null
    ? `${formatLong(day.day)}: nothing scheduled`
    : `${formatLong(day.day)}: ${formatPercent(day.completion_rate)}, ${day.completed} of ${day.scheduled} habits`

/** One column per week, Monday at the top. Each day opens its tracking page. */
export function Heatmap({ days }: { days: DaySummary[] }) {
  const scroller = useRef<HTMLDivElement>(null)
  useEffect(() => {
    // On narrow screens, start on the most recent weeks.
    scroller.current?.scrollTo({ left: scroller.current.scrollWidth })
  }, [])

  const weeks: DaySummary[][] = []
  days.forEach((day, index) => {
    if (index % 7 === 0) weeks.push([])
    weeks.at(-1)!.push(day)
  })

  return (
    <div>
      <div ref={scroller} className="overflow-x-auto pb-1">
        <div className="grid min-w-[520px] auto-cols-fr grid-flow-col gap-[3px]">
          {weeks.map((week, index) => {
            const month = formatMonthShort(week[0]!.day)
            const previous = weeks[index - 1]
            const isNewMonth = !previous || formatMonthShort(previous[0]!.day) !== month
            return (
              <div key={week[0]!.day} className="flex min-w-0 flex-col gap-[3px]">
                <span className="h-4 shrink-0 overflow-visible text-[11px] leading-none whitespace-nowrap text-muted-foreground">
                  {isNewMonth && index < weeks.length - 2 && index !== 0 ? month : ''}
                </span>
                {week.map((day) => (
                  <Link
                    key={day.day}
                    to={`/track/${day.day}`}
                    // 180 tab stops would trap keyboard users; the tracking page has date controls.
                    tabIndex={-1}
                    title={describe(day)}
                    aria-label={describe(day)}
                    className={cn(
                      'block aspect-square w-full shrink-0 rounded-[3px] hover:ring-2 hover:ring-ring',
                      day.completion_rate == null && 'border border-border',
                    )}
                    style={
                      day.completion_rate == null
                        ? undefined
                        : { background: `var(--heat-${level(day.completion_rate)})` }
                    }
                  />
                ))}
              </div>
            )
          })}
        </div>
      </div>
      <div className="mt-3 flex items-center gap-1.5 text-xs text-muted-foreground">
        <span className="mr-0.5">0%</span>
        {[0, 1, 2, 3, 4].map((step) => (
          <span
            key={step}
            aria-hidden
            className="size-3 rounded-[3px]"
            style={{ background: `var(--heat-${step})` }}
          />
        ))}
        <span className="ml-0.5">100%</span>
        <span aria-hidden className="ml-3 size-3 rounded-[3px] border" />
        Nothing scheduled
      </div>
    </div>
  )
}
